import asyncio
import json
from time import perf_counter as now

import apps
import browser_actions
import httpx
from brain import fast_action, local, unchanged, normalize_command


class Agent:
    def __init__(self, desktop, locate, mode, live, report=None, interpret=None, planner=None):
        self.planner = planner
        self.interpret = interpret
        self.report = report
        self.desktop, self.locate = desktop, locate
        self.mode, self.live = mode, live
        self.latest = self.task = self.frame = self.action = None
        self.version = self.calls = 0
        self.final = False
        self.target = None
        self.route = "local"
        self.finalized = asyncio.Event()
        self.completed = asyncio.Event()
        self.text = ""
        self.ready = asyncio.Event()
        self.stop = asyncio.Event()

    async def observe(self):
        while True:
            start = now()
            self.latest = await self.desktop.capture()
            await asyncio.sleep(max(0.001, 1/30 - (now() - start)))

    def submit(self, text, final, end=None):
        text = normalize_command(text)
        if text.lower() == "stop":
            self.stop.set()
            return
        if not text or self.stop.is_set():
            return
        if self.text != text or self.final:
            self.completed.clear()
            self.finalized.clear()
            self.version += 1
            if self.task:
                self.task.cancel()
            self.ready.clear()
            self.action = self.frame = None
            self.text = text
            self.window = self.desktop.focus()
            self.task = None
        self.final = final
        self.end = end
        if final:
            self.finalized.set()
        if self.task is None and (final or self.mode != "sequential"):
            self.task = asyncio.create_task(self.plan(self.version, text, final))
        if final and self.action:
            self.ready.set()

    async def plan(self, version, text, immediate):
        try:
            if self.planner is not None:
                from planner import run_task
                await self.finalized.wait()
                if version != self.version or self.stop.is_set():
                    return
                action = fast_action(text)
                if action == ("skip",):
                    await run_task(self, version, text)
                    return
            else:
                action = local(text)
            started = now()
            window = self.window
            if not immediate:
                try:
                    await asyncio.wait_for(self.finalized.wait(), timeout=0.15)
                except TimeoutError:
                    pass
            frame = target = None
            route = "local"
            if self.interpret and browser_actions.needs_interpretation(text, action):
                if not self.final:
                    await self.finalized.wait()
                if version != self.version or self.stop.is_set():
                    return
                started = now()
                route = "language"
                self.calls += 1
                try:
                    action = await asyncio.wait_for(self.interpret(text), 2.8)
                except (httpx.TimeoutException, TimeoutError):
                    action = ("timeout",)
            if action is None:
                stream = self.mode != "sequential"
                frame = self.latest if stream else None
                if frame is None:
                    frame = await self.desktop.capture()
                if self.mode == "hybrid" and window and hasattr(self.desktop, "accessibility"):
                    route = "uia"
                    match = await self.desktop.accessibility.find(window, text, frame.size)
                    if match is not None:
                        if match:
                            target = match
                            action = ("click", *target.center)
                        else:
                            action = ("skip",)
                if version != self.version or self.stop.is_set():
                    return
                if not window or window != self.desktop.focus():
                    action = ("skip",)
                if action is None and self.planner is not None:
                    await run_task(self, version, text)
                    return
                if action is None and self.locate is None:
                    action = ("skip",)
                if action is None:
                    route = "vision"
                    self.calls += 1
                    try:
                        action = await asyncio.wait_for(self.locate(text, frame, stream), 5)
                    except (httpx.TimeoutException, TimeoutError):
                        action = ("timeout",)
            if version == self.version:
                self.frame, self.action, self.created = frame, action, started
                self.route, self.target = route, target
                self.plan_ms = round((now() - started) * 1000)
                if self.final:
                    self.ready.set()
        except Exception as exc:
            if self.report:
                self.report("Plan failed", type(exc).__name__, None)
            print("Plan failed", type(exc).__name__, getattr(getattr(exc, "response", None), "status_code", ""))

    async def execute(self):
        while True:
            await self.ready.wait()
            self.ready.clear()
            version, action, window = self.version, self.action, self.window
            valid = action[0] not in ("skip", "timeout")
            if action[0] == "click":
                frame = self.frame
                target = self.target
                if target:
                    fresh, current = await asyncio.gather(
                        self.desktop.accessibility.find(window, self.text, frame.size),
                        self.desktop.capture())
                    valid = fresh == target and self.desktop.owns_point(window, *target.center)
                else:
                    current = await self.desktop.capture()
                valid = valid and unchanged(frame, current, *action[1:])
            if version != self.version or self.stop.is_set():
                continue
            valid = valid and window and window == self.desktop.focus() and now()-self.created < 3
            result = None
            if valid and action[0] in ("open", "close", "calculate", "browser"):
                handler = browser_actions if action[0] == "browser" else apps
                if self.route != "language":
                    self.route = "browser" if handler is browser_actions else "apps"
                try:
                    result = await handler.perform(self.desktop, action, window, self.live,
                        lambda: version == self.version and not self.stop.is_set())
                except Exception as error:
                    result = "App error " + type(error).__name__
                if version != self.version or self.stop.is_set():
                    continue
                valid = result.startswith(("Preview ", "Focused ", "Close requested", "Calculation sent", "Search submitted", "New tab requested"))
            elif valid and self.live:
                self.desktop.send(action, window)
            if not valid and result is None:
                if action[0] == "timeout":
                    result = "Timed out • no action"
                elif action[0] != "skip":
                    result = "Target changed or expired"
                elif self.route == "local":
                    result = "Unsupported phrase"
                else:
                    result = "No safe unique target"
            elapsed = round((now()-self.end)*1000) if self.end else None
            self.completed.set()
            if self.report:
                self.report(result or ("Sent" if self.live else "Preview"),
                            self.route, elapsed)
            print(json.dumps(dict(mode=self.mode, action=action[0], calls=self.calls,
                route=self.route, plan_ms=self.plan_ms,
                status=("sent" if self.live else "preview") if valid else "rejected",
                target=action[1:] if action[0]=="click" else None, estimated_ms=elapsed)), flush=True)
