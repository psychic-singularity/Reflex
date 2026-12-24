import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, patch

import httpx
from PIL import Image

from agent import Agent
from brain import local
from browser_actions import perform, validated_plan


class BrowserTests(unittest.IsolatedAsyncioTestCase):
    def test_compound(self):
        self.assertEqual(local("Open Chrome and search for engineering internships"),
                         ("browser", "chrome", "engineering internships"))
        self.assertEqual(local("Launch Example and then look up cats and dogs"),
                         ("browser", "example", "cats and dogs"))
        self.assertEqual(local("In Example, search for books"),
                         ("browser", "example", "books"))

    def test_tab(self):
        self.assertEqual(local("open new tab"), ("browser", "", ""))
        self.assertEqual(local("Please create a new tab in Example"), ("browser", "example", ""))
        self.assertEqual(local("open a new tab and search for music"), ("browser", "", "music"))
        self.assertEqual(local("open notepad"), ("open", "notepad"))

    def test_text_plan_constraints(self):
        phrase = "run a web search for blue glass"
        plan = dict(intent="search", browser="", query="blue glass")
        self.assertEqual(validated_plan(plan, phrase), ("browser", "", "blue glass"))
        for change in [dict(query="other"), dict(intent="execute"), dict(extra=True)]:
            self.assertEqual(validated_plan({**plan, **change}, phrase), ("skip",))

    async def test_unknown_window(self):
        with patch("browser_actions.executable", return_value=None):
            result = await perform(Mock(), ("browser", "", ""), 5, True, lambda: True)
            self.assertIn("registered browser", result)

    async def test_preview_without_input(self):
        with patch("browser_actions.browsers", return_value=[{"Name":"Example","AppID":"path"}]):
            self.assertEqual(await perform(Mock(), ("browser","example","query"), 1,
                                           False, lambda: True), "Preview search")

    async def test_timeout_does_not_dispatch(self):
        d = Mock()
        d.focus.return_value = 1
        d.capture = AsyncMock(return_value=Image.new("RGB", (100,100)))
        d.accessibility.find = AsyncMock(return_value=None)
        report = Mock()
        a = Agent(d, AsyncMock(side_effect=httpx.ReadTimeout("timeout")), "hybrid", True, report)
        job = asyncio.create_task(a.execute())
        try:
            a.submit("click the missing control", True)
            await asyncio.wait_for(a.completed.wait(), 1)
            d.send.assert_not_called()
            self.assertIn("Timed out", report.call_args.args[0])
        finally:
            job.cancel()
            await asyncio.gather(job, return_exceptions=True)

    async def test_language_waits_for_final(self):
        d = Mock()
        d.focus.return_value = 1
        interpret = AsyncMock(return_value=("browser","","trees"))
        a = Agent(d, None, "hybrid", False, interpret=interpret)
        a.submit("run a web search for trees", False)
        await asyncio.sleep(.2)
        interpret.assert_not_awaited()
        a.submit("run a web search for trees", True)
        await asyncio.wait_for(a.task, 1)
        interpret.assert_awaited_once()
        self.assertEqual(a.action, ("browser","","trees"))
