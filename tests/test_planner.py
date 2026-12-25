import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from PIL import Image
from agent import Agent
from planner import validate


class Desktop:
    window = 1
    def __init__(self):
        self.image = Image.new('RGB', (100, 100))
        self.sent = []
        self.context = (123, (1,50,50))
    async def input_context(self, window): return self.context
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
        self.agent = Agent(self.desktop, planner, 'hybrid', live,
                           lambda *args: self.reports.append(args[0]))
        return self.agent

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

    async def test_one_word_partial_waits_for_final_and_correction_cancels(self):
        async def planner(*args): return {'action': 'key', 'key': 'tab'}
        a = self.setup_agent(planner, False)
        a.submit('first', False)
        old = a.task
        await asyncio.sleep(0)
        self.assertEqual(a.calls, 0)
        a.submit('corrected request', True)
        await asyncio.gather(old, return_exceptions=True)
        await a.task
        self.assertEqual(a.calls, 1)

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
        async def plan(goal, context):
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

    async def test_only_one_replacement_then_latest_final(self):
        requests = asyncio.Queue()
        active = peak = 0

        async def plan(text, context):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            requests.put_nowait(text)
            try:
                if text != "press tab":
                    await asyncio.Event().wait()
                return {"action": "key", "key": "tab"}
            finally:
                await asyncio.sleep(0)
                active -= 1

        a = self.mapped(plan)
        async with asyncio.timeout(2):
            for text in ("press left", "press right"):
                a.submit(text, False)
                self.assertEqual(await requests.get(), text)
            a.submit("press down", False)
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            self.assertEqual(a.calls, 2)
            self.assertFalse(self.desktop.sent)
            a.submit("press tab", True)
            await a.task
        self.assertEqual((a.calls, peak), (3, 1))
        self.assertEqual(self.desktop.sent, [("key", "tab")])

    async def test_first_word_prefetch_and_fresh_context_each_turn(self):
        plan = AsyncMock(return_value={"action": "key", "key": "tab"})
        a = self.mapped(plan)
        self.desktop.input_context = AsyncMock(wraps=self.desktop.input_context)
        for turn in range(2):
            self.desktop.context = (turn + 1, None)
            a.submit("press", False)
            async with asyncio.timeout(1):
                while self.lookup.await_count < turn + 1 or self.desktop.input_context.await_count < 2*turn + 1:
                    await asyncio.sleep(0)
            self.assertEqual(plan.await_count, turn)
            a.submit("press tab", True)
            await a.task
        self.assertEqual(self.desktop.sent, [("key", "tab")] * 2)

    async def test_click_does_not_wait_for_keyboard_context(self):
        a = self.mapped(AsyncMock(return_value={"action": "click", "id": 0}))
        pending = asyncio.Event()
        async def slow(window):
            pending.set()
            await asyncio.Event().wait()
        self.desktop.input_context = slow
        a.submit("choose seven", True)
        await asyncio.wait_for(a.task, 1)
        self.assertTrue(pending.is_set())
        self.assertEqual(self.desktop.sent, [("click", 50, 50)])

    async def test_revised_draft_never_sent(self):
        started = asyncio.Event()
        async def plan(goal, context):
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
        self.assertIn("No safe single action", self.reports)
        self.assertFalse(self.desktop.sent)

    async def test_early_visual_fallback_waits_to_dispatch(self):
        planner = AsyncMock(side_effect=[{"action":"image"}, {"action":"click","x":500,"y":500}])
        a = self.mapped(planner)
        a.submit("pick the blue one", False)
        async with asyncio.timeout(1):
            while a.calls < 2:
                await asyncio.sleep(.01)
        self.assertFalse(self.desktop.sent)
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

    async def test_early_image_is_discarded_on_correction(self):
        started = asyncio.Event()
        async def plan(text, image):
            self.assertIsInstance(image, Image.Image)
            started.set()
            return {"action":"click","x":500,"y":500} if text == "find the circle" else {"action":"blocked"}
        a = self.mapped(plan)
        self.lookup.return_value = []
        a.submit("find the circle", False)
        await asyncio.wait_for(started.wait(), 1)
        self.assertFalse(self.desktop.sent)
        a.submit("cancel the click", True)
        await a.task
        self.assertEqual(a.calls, 2)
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

    async def test_unrelated_pixels_do_not_stop_input(self):
        for action in ({"action":"type","text":"Hi"}, {"action":"key","key":"tab"},
                       {"action":"scroll","amount":-4}):
            async def plan(*args):
                self.desktop.image.putpixel((1, 1), (255,255,255))
                return action
            agent = self.mapped(plan)
            agent.submit("one instruction", True)
            await agent.task
            self.assertEqual(len(self.desktop.sent), 1)
            self.assertEqual(agent.calls, 1)

    async def test_changed_destination_still_rejected(self):
        for action, changed in (({"action":"type","text":"Hi"}, (456,(1,50,50))),
                                ({"action":"scroll","amount":-4}, (123,(1,10,10)))):
            async def plan(*args):
                self.desktop.context = changed
                return action
            agent = self.mapped(plan)
            agent.submit("one instruction", True)
            await agent.task
            self.assertFalse(self.desktop.sent)
            self.assertIn("Target changed or expired", self.reports)

    async def test_no_second_action_after_visual_input(self):
        plan = AsyncMock(side_effect=[{"action":"image"}, {"action":"type","text":"Hi"}])
        agent = self.mapped(plan)
        agent.submit("write a greeting", True)
        await agent.task
        self.assertEqual(self.desktop.sent, [("type","Hi")])
        self.assertEqual(agent.calls, 2)

    async def test_fixture_rejects_app_launch(self):
        agent = self.mapped(AsyncMock(return_value={"action":"open","name":"Example"}))
        agent.clicks_only = True
        with patch("apps.perform") as launch:
            agent.submit("open Example", True)
            await agent.task
            launch.assert_not_awaited()

    async def test_pointer_jitter_inside_same_window(self):
        for handle in (1, 2):
            async def plan(*args):
                self.desktop.context = (123, (handle, 51, 51))
                return {"action":"scroll","amount":-4}
            agent = self.mapped(plan)
            agent.submit("scroll a little", True)
            await agent.task
            self.assertEqual(len(self.desktop.sent), int(handle == 1))

    async def test_unverifiable_keyboard_focus_fails_closed(self):
        agent = self.mapped(AsyncMock(return_value={"action":"key","key":"enter"}))
        self.desktop.context = (None, None)
        agent.submit("press enter", True)
        await agent.task
        self.assertFalse(self.desktop.sent)
        self.assertIn("Cannot verify keyboard focus", self.reports)

    async def test_final_punctuation_or_case_reuses_draft_for_click(self):
        started = asyncio.Event()
        async def plan(goal, context):
            started.set()
            return {"action": "click", "id": 0}
        agent = self.mapped(plan)
        agent.submit("click seven", False)
        await asyncio.wait_for(started.wait(), 1)
        agent.submit("Click seven.", True)
        await agent.task
        self.assertEqual(agent.calls, 1)
        self.assertEqual(self.desktop.sent, [("click", 50, 50)])

    async def test_final_case_change_replans_literal_typing(self):
        seen = []
        async def plan(goal, context):
            seen.append(goal)
            return {"action": "type", "text": "hello world" if len(seen) == 1 else "Hello World"}
        agent = self.mapped(plan)
        agent.submit("type hello world", False)
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        agent.submit("type Hello World.", True)
        await agent.task
        self.assertEqual(seen, ["type hello world", "type Hello World."])
        self.assertEqual(self.desktop.sent, [("type", "Hello World")])

    async def test_discarded_draft_recorded_on_revision(self):
        started = asyncio.Event()
        seen = []
        async def plan(goal, context):
            seen.append((goal, agent.discarded_draft))
            if goal == "click seven":
                started.set()
                await asyncio.Event().wait()
            return {"action": "click", "id": 0}
        agent = self.mapped(plan)
        agent.submit("click seven", False)
        await asyncio.wait_for(started.wait(), 1)
        old = agent.task
        agent.submit("click eight", False)
        await asyncio.gather(old, return_exceptions=True)
        agent.submit("Click eight.", True)
        await agent.task
        self.assertEqual(seen[1], ("click eight", "click seven"))
        # Next turn clears discarded draft.
        agent.submit("click seven", True)
        await agent.task
        self.assertIsNone(agent.discarded_draft)

    async def test_local_fast_exact_click_skips_model_and_revalidates(self):
        plan = AsyncMock()
        agent = self.mapped(plan)
        agent.local_fast = True
        self.entries = [("7", self.target)]
        self.lookup.return_value = self.entries
        agent.submit("click seven", False)
        await asyncio.sleep(0.02)
        self.assertFalse(self.desktop.sent)
        agent.submit("Click seven.", True)
        await agent.task
        plan.assert_not_awaited()
        self.assertEqual(self.desktop.sent, [("click", 50, 50)])
        self.assertEqual(agent.route, "local")
        # Moved target is still rejected on local fast path.
        self.desktop.sent.clear()
        self.lookup.side_effect = [self.entries, [("7", SimpleNamespace(center=(80, 50), identity=1))]]
        agent.submit("click 7", True)
        await agent.task
        self.assertFalse(self.desktop.sent)
        self.assertIn("Target changed or expired", self.reports)

    async def test_local_fast_correction_ambiguous_compound_and_negation_use_model(self):
        for phrase in ("click seven, actually click eight", "click seven wait click eight",
                       "click seven then type hi", "don't click seven", "click the blue button"):
            plan = AsyncMock(return_value={"action": "blocked"})
            agent = self.mapped(plan)
            agent.local_fast = True
            self.lookup.return_value = [("7", self.target), ("8", SimpleNamespace(center=(80, 50), identity=2))]
            agent.submit(phrase, True)
            await agent.task
            self.assertGreaterEqual(plan.await_count, 1, phrase)
            self.assertFalse(self.desktop.sent, phrase)
        # Duplicate label must fall through to the model.
        plan = AsyncMock(return_value={"action": "blocked"})
        agent = self.mapped(plan)
        agent.local_fast = True
        self.lookup.return_value = [("7", self.target), ("7", SimpleNamespace(center=(80, 50), identity=2))]
        agent.submit("click seven", True)
        await agent.task
        self.assertEqual(plan.await_count, 1)
        self.assertFalse(self.desktop.sent)

    async def test_local_fast_scroll_key_hotkey_and_clicks_only(self):
        for phrase, expected in (("scroll down", ("scroll", -4)),
                                 ("scroll up 2", ("scroll", 2)),
                                 ("press tab", ("key", "tab")),
                                 ("ctrl a", ("hotkey", ("ctrl", "a")))):
            plan = AsyncMock()
            agent = self.mapped(plan)
            agent.local_fast = True
            agent.submit(phrase, True)
            await agent.task
            plan.assert_not_awaited()
            self.assertEqual(self.desktop.sent, [expected], phrase)
        # clicks_only never dispatches scroll/key/hotkey locally.
        plan = AsyncMock(return_value={"action": "scroll", "amount": -4})
        agent = self.mapped(plan)
        agent.local_fast = True
        agent.clicks_only = True
        agent.submit("scroll down", True)
        await agent.task
        self.assertEqual(plan.await_count, 1)
        self.assertFalse(self.desktop.sent)
