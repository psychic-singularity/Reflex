import asyncio
import json
import unittest
from unittest.mock import AsyncMock

import httpx
from PIL import Image

from agent import Agent
from brain import point
from planner import next_action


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
        self.assertEqual(reports, ["Gemini timed out", "Preview key"])
        desk.send.assert_not_called()
