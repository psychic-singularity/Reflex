import json
import unittest

import httpx

from benchmarks.openrouter_probe import discover, probe


class OpenRouterTests(unittest.IsolatedAsyncioTestCase):
    async def test_discovery_excludes_auto_and_paid(self):
        def reply(request):
            if request.url.path.endswith("/models"):
                return httpx.Response(200, json={"data":[
                    {"id": model, "architecture":{"input_modalities":["image"], "output_modalities":["text"]}}
                    for model in ("openrouter/free","example/paid","example/ok:free")]})
            self.assertIn("example/ok:free", request.url.path)
            return httpx.Response(200, json={"data":{"endpoints":[
                {"tag":"costly","pricing":{"prompt":"0.1","completion":"0"}},
                {"tag":"chosen","pricing":{"prompt":"0","completion":"0"}}]}})

        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            self.assertEqual([m async for m in discover(client)], [("example/ok:free","chosen")])

    async def test_pinned_stream(self):
        def reply(request):
            payload = json.loads(request.content)
            self.assertEqual(payload["provider"], {"only":["fixed"],"allow_fallbacks":False})
            self.assertEqual(payload["model"], "example/model:free")
            event = {"model":payload["model"],"provider":"Fixed",
                     "choices":[{"delta":{"content":'{"x":500,"y":500}'}}]}
            return httpx.Response(200,text="data: "+json.dumps(event)+"\n\n")

        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            row = await probe(client,"example/model:free","fixed","correction",1)
            self.assertEqual((row["provider"], row["outcome"]),("Fixed","hit"))

    async def test_rate_limit_preserved(self):
        transport = httpx.MockTransport(lambda request: httpx.Response(429))
        async with httpx.AsyncClient(transport=transport) as client:
            row = await probe(client,"example/model:free","fixed","label",1)
            self.assertEqual((row["http"], row["outcome"]), (429, "http_error"))
            self.assertFalse(row["served"])
