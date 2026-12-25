import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from PIL import Image

from agent import Agent
from brain import point
from planner import next_action, provider_config


class Tests(unittest.IsolatedAsyncioTestCase):
    def test_bounds(self):
        for value in (-1, True, 1001, "200", None):
            self.assertEqual(point({"x":value,"y":1}, (200,100)), ("skip",))

    async def test_model_payloads(self):
        def reply(request):
            body = json.loads(request.content)
            parts = body["contents"][0]["parts"]
            if len(parts) == 1:
                self.assertEqual(json.loads(parts[0]["text"])["controls"], {"0":"Seven"})
            else:
                self.assertEqual(parts[0]["inlineData"]["mimeType"], "image/jpeg")
            part = {"text": json.dumps({"action":"blocked"})}
            return httpx.Response(200, json={"candidates":[{"content":{"parts":[part]}}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            for context in (["Seven"], Image.new("RGB", (100,100))):
                result = await next_action(client, "fake", "fake", "choose one", context)
                self.assertEqual(result, {"action":"blocked"})

    async def test_cerebras_text_and_image(self):
        for context in (["Seven"], Image.new("RGB", (100, 100))):
            def reply(request):
                self.assertEqual(request.url.host, "api.cerebras.ai")
                self.assertEqual(request.headers["authorization"], "Bearer fake")
                body = json.loads(request.content)
                self.assertEqual(body["reasoning_effort"], "none")
                content = body["messages"][1]["content"]
                if isinstance(context, list):
                    self.assertEqual(json.loads(content[-1]["text"])["controls"], {"0": "Seven"})
                else:
                    self.assertTrue(content[0]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
                return httpx.Response(200, json={"choices": [{
                    "finish_reason": "stop", "message": {"content": '{"action":"blocked"}'}}]})
            async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
                self.assertEqual(await next_action(client, "qwen-3.8-27b", "fake", "choose one",
                                                   context, provider="cerebras"), {"action": "blocked"})

    async def test_openrouter_text_image_and_truncation(self):
        for context in (["Seven"], Image.new("RGB", (100, 100))):
            for finish in ("stop", "length"):
                def reply(request):
                    self.assertEqual(str(request.url), "https://openrouter.ai/api/v1/chat/completions")
                    self.assertEqual(request.headers["authorization"], "Bearer fake")
                    body = json.loads(request.content)
                    self.assertEqual(body["reasoning"], {"enabled": False})
                    self.assertEqual(body["max_tokens"], 256)
                    self.assertEqual(body["provider"], {"sort": "latency"})
                    content = body["messages"][1]["content"]
                    if isinstance(context, list):
                        self.assertEqual(json.loads(content[-1]["text"])["controls"], {"0": "Seven"})
                    else:
                        self.assertTrue(content[0]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
                    return httpx.Response(200, json={"choices": [{
                        "finish_reason": finish, "message": {"content": '{"action":"blocked"}'}}]})
                async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
                    call = next_action(client, "qwen/qwen3.8-27b", "fake",
                                       "choose one", context, provider="openrouter")
                    if finish == "stop":
                        self.assertEqual(await call, {"action": "blocked"})
                    else:
                        with self.assertRaises(ValueError):
                            await call

    def test_openrouter_config(self):
        with patch.dict("os.environ", {"PLANNER_PROVIDER": "openrouter"}, clear=True):
            self.assertEqual(provider_config(), ("openrouter", "qwen/qwen3.8-27b", "OPENROUTER_API_KEY"))
        with patch.dict("os.environ", {"PLANNER_PROVIDER": "openrouter", "OPENROUTER_MODEL": "custom"}, clear=True):
            self.assertEqual(provider_config()[1], "custom")

    async def test_sequential_timeout_does_not_end_next_turn(self):
        desk = AsyncMock()
        desk.focus = lambda: 1
        desk.capture.return_value = Image.new("RGB", (100,100))
        desk.input_context.return_value = (1, None)
        plan = AsyncMock(side_effect=[httpx.ReadTimeout("timeout"), {"action":"key","key":"tab"}])
        reports = []
        agent = Agent(desk, plan, "sequential", False, lambda msg,*args: reports.append(msg))
        agent.submit("press tab", False)
        self.assertIsNone(agent.task)
        for _ in range(2):
            agent.submit("press tab", True)
            await asyncio.wait_for(agent.task, 1)
        self.assertEqual(reports, ["Planner timed out", "Preview key"])
        desk.send.assert_not_called()

    async def test_gemini_schema_media_res_and_discarded_draft(self):
        seen = []
        def reply(request):
            seen.append(json.loads(request.content))
            part = {"text": json.dumps({"action": "blocked"})}
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [part]}}]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            await next_action(client, "gemini-3.1-flash-lite", "fake", "click eight",
                              ["Seven", "Eight"], discarded="click seven")
            await next_action(client, "gemini-3.1-flash-lite", "fake", "click blue",
                              Image.new("RGB", (100, 100)))
        controls_req, image_req = seen
        self.assertIn("responseJsonSchema", controls_req["generationConfig"])
        self.assertNotIn("mediaResolution", controls_req["generationConfig"])
        self.assertIn("click seven", controls_req["systemInstruction"]["parts"][0]["text"])
        self.assertIn("image", controls_req["generationConfig"]["responseJsonSchema"]["properties"]["action"]["enum"])
        self.assertEqual(image_req["generationConfig"]["mediaResolution"], "MEDIA_RESOLUTION_LOW")
        self.assertNotIn("image", image_req["generationConfig"]["responseJsonSchema"]["properties"]["action"]["enum"])

    def test_speech_url_and_flux_ready(self):
        from speech import flux_ready, stream_url
        with patch.dict("os.environ", {"DEEPGRAM_HOST": "api.eu.deepgram.com",
                                       "DEEPGRAM_ENDPOINTING": "150"}, clear=True):
            url, is_flux = stream_url()
            self.assertFalse(is_flux)
            self.assertIn("api.eu.deepgram.com/v1/listen", url)
            self.assertIn("endpointing=150", url)
        with patch.dict("os.environ", {"DEEPGRAM_MODEL": "flux-general-en"}, clear=True):
            url, is_flux = stream_url()
            self.assertTrue(is_flux)
            self.assertIn("/v2/listen?model=flux-general-en", url)
        self.assertTrue(flux_ready({"event": "Update", "end_of_turn_confidence": 0.2,
                                    "words": [{"confidence": 0.9}, {"confidence": 0.85}]}))
        self.assertFalse(flux_ready({"event": "TurnResumed", "end_of_turn_confidence": 0.5,
                                     "words": [{"confidence": 0.9}, {"confidence": 0.9}]}))
        self.assertFalse(flux_ready({"event": "Update", "end_of_turn_confidence": 0.05,
                                     "words": [{"confidence": 0.9}, {"confidence": 0.9}]}))

    def test_sendinput_struct_size_and_vk(self):
        import ctypes
        from main import _INPUT, _vk_for
        expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
        self.assertEqual(ctypes.sizeof(_INPUT), expected)
        self.assertEqual(_vk_for("enter"), 0x0D)
        self.assertEqual(_vk_for("a"), ord("A"))
        with self.assertRaises(ValueError):
            _vk_for("f99")
