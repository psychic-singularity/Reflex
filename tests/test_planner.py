import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from PIL import Image
from agent import Agent
from planner import validate, run_task


class Desktop:
    window = 1
    def __init__(self):
        self.image = Image.new('RGB', (100, 100))
        self.sent = []
    def focus(self): return self.window
    async def capture(self): return self.image.copy()
    def owns_point(self, window, x, y): return True
    def send(self, action, window):
        self.sent.append(action)
        self.image.paste('white', (0, 0, 10, 10))


class PlannerTests(unittest.IsolatedAsyncioTestCase):
    def setup_agent(self, planner, live=True):
        self.desktop = Desktop()
        self.reports = []
        self.agent = Agent(self.desktop, None, 'hybrid', live,
                           lambda *args: self.reports.append(args[0]), planner=planner)
        return self.agent

    async def test_feedback_steps(self):
        seen = []
        async def planner(goal, image, history):
            seen.append((image.getpixel((0, 0)), len(history)))
            return {'action': 'type', 'text': 'hello'} if not history else {'action': 'done'}
        a = self.setup_agent(planner)
        a.submit('write a greeting', True)
        await a.task
        self.assertEqual(self.desktop.sent, [('type', 'hello')])
        self.assertEqual(seen, [((0, 0, 0), 0), ((255, 255, 255), 1)])
        self.assertIn('Task complete', self.reports)

    async def test_preview_no_input_or_second_step(self):
        async def planner(*args): return {'action': 'key', 'key': 'tab'}
        a = self.setup_agent(planner, False)
        a.submit('move to the next field', True)
        await a.task
        self.assertFalse(self.desktop.sent)
        self.assertEqual(a.calls, 1)
        self.assertTrue(a.completed.is_set())

    async def test_stop_during_inference(self):
        async def planner(*args):
            self.agent.submit('stop', True)
            return {'action': 'key', 'key': 'enter'}
        a = self.setup_agent(planner)
        a.submit('finish task', True)
        await a.task
        self.assertFalse(self.desktop.sent)

    async def test_focus_change_during_inference(self):
        async def planner(*args):
            self.desktop.window = 2
            return {'action': 'type', 'text': 'hello'}
        a = self.setup_agent(planner)
        a.submit('write greeting', True)
        await a.task
        self.assertFalse(self.desktop.sent)

    async def test_changed_target(self):
        async def planner(*args):
            self.desktop.image.paste('white', (0, 0, 100, 100))
            return {'action': 'click', 'x': 500, 'y': 500}
        a = self.setup_agent(planner)
        a.submit('choose the control', True)
        await a.task
        self.assertFalse(self.desktop.sent)

    async def test_partial_waits_for_final_and_correction_cancels(self):
        async def planner(*args): return {'action': 'key', 'key': 'tab'}
        a = self.setup_agent(planner, False)
        a.submit('first request', False)
        old = a.task
        await asyncio.sleep(0)
        self.assertEqual(a.calls, 0)
        a.submit('corrected request', True)
        await asyncio.gather(old, return_exceptions=True)
        await a.task
        self.assertEqual(a.calls, 1)

    async def test_step_limit(self):
        async def planner(*args): return {'action': 'wait'}
        a = self.setup_agent(planner)
        a.window = 1
        await run_task(a, a.version, 'wait forever', max_steps=1)
        self.assertIn('Task step limit reached', self.reports)

    async def test_invalid_response_fails_closed(self):
        async def planner(*args): return {'action': 'shell', 'text': 'anything'}
        a = self.setup_agent(planner)
        a.submit('do something', True)
        await a.task
        self.assertFalse(self.desktop.sent)
        self.assertTrue(a.completed.is_set())

    def test_schema_rejects_arbitrary_input(self):
        for data in ({'action':'hotkey','keys':['win','r']},
                     {'action':'click','x':True,'y':500},
                     {'action':'type','text':'a\nb'},
                     {'action':'scroll','amount':True},
                     {'action':'done','extra':1}, {'action':'key','key':[]}):
            with self.assertRaises(ValueError): validate(data, (100,100))

    async def dispatch(self, text):
        worker = asyncio.create_task(self.agent.execute())
        try:
            self.agent.submit(text, True)
            await asyncio.wait_for(self.agent.completed.wait(), 1)
        finally:
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)

    async def test_direct_actions_skip_cloud(self):
        planner = AsyncMock()
        self.setup_agent(planner)
        for text in ("scroll down", "press tab", "type Hello"):
            await self.dispatch(text)
        self.assertEqual(self.desktop.sent, [("scroll", -4), ("key", "tab"), ("type", "Hello")])
        planner.assert_not_awaited()

    async def test_accessible_click_rechecked_and_ambiguity_rejected(self):
        planner = AsyncMock()
        self.setup_agent(planner)
        target = SimpleNamespace(center=(50, 50))
        lookup = AsyncMock(side_effect=[target, target, target, False, False])
        self.desktop.accessibility = SimpleNamespace(find=lookup)
        self.desktop.owns_point = lambda *args: True
        for _ in range(3):
            await self.dispatch("click seven")
        self.assertEqual(self.desktop.sent, [("click", 50, 50)])
        self.assertEqual(lookup.await_count, 5)
        planner.assert_not_awaited()

    async def test_missing_label_and_compound_goals_keep_planner(self):
        planner = AsyncMock(return_value={"action": "blocked"})
        self.setup_agent(planner)
        self.desktop.accessibility = SimpleNamespace(find=AsyncMock(return_value=None))
        for text in ("click the blue circle", "type hello then press tab", "type hello into the box"):
            await self.dispatch(text)
        self.assertEqual(planner.await_count, 3)
        self.assertFalse(self.desktop.sent)

    async def test_direct_preview_and_stop(self):
        planner = AsyncMock()
        a = self.setup_agent(planner, False)
        await self.dispatch("press tab")
        a.live = True
        a.submit("type Hello", False)
        a.submit("stop", True)
        a.task.cancel()
        await asyncio.gather(a.task, return_exceptions=True)
        self.assertFalse(self.desktop.sent)
        planner.assert_not_awaited()
