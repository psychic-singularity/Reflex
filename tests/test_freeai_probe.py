import json
import unittest

import httpx

from benchmarks.freeai_probe import probe, sample


class FreeAIProbeTests(unittest.IsolatedAsyncioTestCase):
    async def test_streamed_point_and_backend(self):
        def reply(request):
            chunks = [json.dumps({"model":"alternate","choices":[{"delta":{"content":part}}]})
                      for part in ('{"x":820,', '"y":500}')]
            return httpx.Response(200, text="".join("data: "+chunk+"\n\n" for chunk in chunks))

        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            row = await probe(client,"requested","color",2)
            self.assertEqual(row["outcome"],"hit")
            self.assertEqual(row["served"],"alternate")
            self.assertEqual(row["model"],"requested")
            self.assertEqual((await probe(client,"requested","missing",0))["outcome"],"false_click")

    async def test_abstention(self):
        def reply(request):
            event = {"choices":[{"delta":{"content":"{}"}}]}
            return httpx.Response(200, text="data: "+json.dumps(event)+"\n\n")

        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            self.assertEqual((await probe(client,"requested","missing",0))["outcome"],"abstained")
            self.assertEqual((await probe(client,"requested","label",0))["outcome"],"no_point")

    def test_color_alignment(self):
        for index in range(3):
            image,_ = sample("color",index)
            self.assertEqual(image.getpixel((130+230*index,175)), (25,94,228))
