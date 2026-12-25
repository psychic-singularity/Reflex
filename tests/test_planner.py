import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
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
        a.final = True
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

    def mapped(self, planner):
        agent = self.setup_agent(planner)
        self.target = SimpleNamespace(center=(50, 50), identity=1)
        self.entries = [("Seven", self.target)]
        self.lookup = AsyncMock(return_value=self.entries)
        self.desktop.accessibility = SimpleNamespace(controls=self.lookup)
        return agent

    async def test_early_map_waits_for_final_and_reuses_decision(self):
        ready = asyncio.Event()
        async def plan(goal, context, history):
            self.assertEqual(context, ["Seven"])
            ready.set()
            return {"action":"click", "id":0}
        a = self.mapped(plan)
        a.submit("hit number seven", False)
        await asyncio.wait_for(ready.wait(), 1)
        self.assertFalse(self.desktop.sent)
        a.submit("hit number seven", True)
        await a.task
        self.assertEqual(self.desktop.sent, [("click",50,50)])
        self.assertEqual((a.calls, self.lookup.await_count), (1,2))

    async def test_revised_draft_never_sent(self):
        started = asyncio.Event()
        async def plan(goal, context, history):
            started.set()
            return {"action":"click", "id":0} if goal == "choose seven" else {"action":"blocked"}
        a = self.mapped(plan)
        a.submit("choose seven", False)
        await asyncio.wait_for(started.wait(), 1)
        old = a.task
        a.submit("actually cancel that", True)
        await asyncio.gather(old, return_exceptions=True)
        await a.task
        self.assertEqual(a.calls, 2)
        self.assertFalse(self.desktop.sent)

    async def test_invalid_ambiguous_or_moved_control(self):
        for index in (True, -1, 1, 0):
            a = self.mapped(AsyncMock(return_value={"action":"click", "id":index}))
            self.lookup.side_effect = [self.entries, [("Seven", SimpleNamespace(center=(55,50), identity=1))]]
            a.submit("choose seven", True)
            await a.task
            self.assertFalse(self.desktop.sent)
        self.lookup.side_effect = [self.entries * 2]
        a.submit("choose seven", True)
        await a.task
        self.assertIn("Ambiguous control", self.reports)
        self.assertFalse(self.desktop.sent)

    async def test_visual_fallback_requires_final(self):
        planner = AsyncMock(side_effect=[{"action":"image"}, {"action":"click","x":500,"y":500}])
        a = self.mapped(planner)
        a.submit("pick the blue one", False)
        async with asyncio.timeout(1):
            while not a.calls:
                await asyncio.sleep(.01)
        self.assertEqual(a.calls, 1)
        a.submit("pick the blue one", True)
        await a.task
        self.assertIsInstance(planner.await_args.args[1], Image.Image)
        self.assertEqual(self.desktop.sent, [("click",50,50)])

    async def test_single_input_no_completion_request(self):
        planner = AsyncMock(return_value={"action":"scroll","amount":-4})
        a = self.mapped(planner)
        a.submit("move farther down the page", True)
        await a.task
        self.assertEqual(self.desktop.sent, [("scroll",-4)])
        planner.assert_awaited_once()

    async def test_compound_uses_fresh_screens_until_done(self):
        planner = AsyncMock(side_effect=[
            {"action":"image"}, {"action":"key","key":"tab"},
            {"action":"type","text":"hello"}, {"action":"done"}])
        a = self.mapped(planner)
        a.submit("move to the next field and write hello", True)
        await a.task
        self.assertEqual(self.desktop.sent, [("key","tab"), ("type","hello")])
        self.assertIn("Task complete", self.reports)
        self.assertEqual(self.lookup.await_count, 1)
        self.assertEqual(a.calls, 4)

    async def test_no_mapping_never_sends_early_image(self):
        planner = AsyncMock(return_value={"action":"blocked"})
        a = self.mapped(planner)
        self.lookup.return_value = []
        a.submit("find the circle", False)
        async with asyncio.timeout(1):
            while not self.lookup.await_count:
                await asyncio.sleep(.01)
        planner.assert_not_awaited()
        a.submit("find the circle", True)
        await a.task
        self.assertIsInstance(planner.await_args.args[1], Image.Image)
        self.assertFalse(self.desktop.sent)

    async def test_local_launch_from_panel_waits_for_final(self):
        planner = AsyncMock()
        a = self.setup_agent(planner)
        self.desktop.panel = 1
        with patch("apps.installed", return_value=[{"Name":"Sample App","AppID":"id"}]), \
             patch("apps.activate", return_value=2) as activate:
            a.submit("open sample app", False)
            await asyncio.sleep(.20)
            activate.assert_not_awaited()
            a.submit("open sample app", True)
            await a.task
            activate.assert_awaited_once()
        planner.assert_not_awaited()
        self.assertIn("Focused Sample App", self.reports)

    async def test_panel_preview_and_non_launch_stay_inert(self):
        planner = AsyncMock()
        a = self.setup_agent(planner, False)
        self.desktop.panel = 1
        with patch("apps.installed", return_value=[{"Name":"Example","AppID":"id"}]), \
             patch("apps.activate") as activate:
            a.submit("launch Example", True)
            await a.task
            self.assertIn("Preview open", self.reports)
            a.live = True
            a.submit("type something", True)
            await a.task
            activate.assert_not_awaited()
        planner.assert_not_awaited()
        self.assertFalse(self.desktop.sent)

    async def test_paraphrased_launch_requires_spoken_name(self):
        for name in ("Sample", "Invented"):
            a = self.mapped(AsyncMock(return_value={"action":"open","name":name}))
            with patch("apps.installed", return_value=[{"Name":"Sample","AppID":"id"}]), \
                 patch("apps.activate", return_value=2) as activate:
                a.submit("bring up Sample", True)
                await a.task
                self.assertEqual(activate.await_count, int(name == "Sample"))
