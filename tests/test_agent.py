import asyncio
import unittest

import httpx
from PIL import Image
from agent import Agent
from brain import local, locate, point


class Fake:
    window = 1

    def __init__(self):
        self.image = Image.new("RGB", (200, 100))
        self.sent = []

    async def capture(self):
        return self.image.copy()

    def focus(self):
        return self.window

    def send(self, action, window):
        self.sent.append(action)


class Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.d = Fake()

        async def vision(text, image, stream):
            return ("click", 100 if text.endswith("one") else 150, 50)

        self.a = Agent(self.d, vision, "concurrent", True)
        self.worker = asyncio.create_task(self.a.execute())

    async def asyncTearDown(self):
        self.worker.cancel()
        await asyncio.gather(self.worker, return_exceptions=True)

    async def finish(self):
        await asyncio.wait_for(self.a.completed.wait(), 1)
        self.worker.result() if self.worker.done() else None

    async def test_correction(self):
        self.a.submit("click one", False)
        await self.a.task
        self.assertFalse(self.d.sent)
        self.a.submit("click two", True)
        await self.finish()
        self.assertEqual(self.d.sent, [("click", 150, 50)])

    async def test_moved(self):
        self.a.submit("click one", False)
        await self.a.task
        self.d.image.paste("white", (85, 40, 115, 60))
        self.a.submit("click one", True)
        await self.finish()
        self.assertFalse(self.d.sent)

    async def test_focus(self):
        self.a.submit("type hello", True)
        self.d.window = 2
        await self.finish()
        self.assertFalse(self.d.sent)

    async def test_stop(self):
        self.a.submit("press enter", True)
        self.a.submit("stop", True)
        await self.a.task
        await asyncio.sleep(0)
        self.assertFalse(self.d.sent)

    async def test_sequential(self):
        self.a.mode = "sequential"
        self.a.submit("click one", False)
        self.assertIsNone(self.a.task)
        self.a.submit("click one", True)
        await self.finish()
        self.assertEqual(self.d.sent, [("click", 100, 50)])

    async def test_preview(self):
        self.a.live = False
        self.a.submit("scroll down", True)
        await self.finish()
        self.assertFalse(self.d.sent)
        self.assertEqual(self.a.calls, 0)

    def test_bounds(self):
        for value in (-1, True, 1001, "200", None):
            self.assertEqual(point({"x":value,"y":1}, (200,100)), ("skip",))
        self.assertEqual(local("press delete"), ("skip",))
        self.assertEqual(local("type a\nb"), ("skip",))
        self.assertEqual(local("type Hello"), ("type", "Hello"))

    async def test_stream(self):
        import json
        def reply(request):
            lines = ["data: " + json.dumps({"candidates":[{"content":{"parts":[{"text":s}]}}]})
                     for s in ('{"x":500,', '"y":250}')]
            return httpx.Response(200, text="\n\n".join(lines))
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            result = await locate(client, "fake", "fake", "click one", self.d.image, True)
            self.assertEqual(result, ("click", 100, 25))
