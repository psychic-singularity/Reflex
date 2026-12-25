"""One cancellable decision per spoken instruction."""
import asyncio
from time import perf_counter as now

import httpx

import apps
from brain import normalize_command, unchanged
from planner import validate


class Agent:
    def __init__(self, desktop, planner, mode, live, report=None, *, clicks_only=False):
        self.desktop, self.planner, self.mode = desktop, planner, mode
        self.live, self.report, self.clicks_only = live, report, clicks_only
        self.latest = self.task = self.action = None
        self.version = self.calls = 0
        self.final = self.drafted = False
        self.text, self.route = "", "local"
        self.finalized = asyncio.Event()
        self.completed = asyncio.Event()
        self.stop = asyncio.Event()

    async def observe(self):
        while True:
            start = now()
            self.latest = await self.desktop.capture()
            await asyncio.sleep(max(.001, 1/30 - (now() - start)))

    def submit(self, text, final, end=None):
        text = text.strip()
        if normalize_command(text).lower().rstrip(".!?") == "stop":
            self.stop.set()
            self.finalized.set()
            return
        if not text or self.stop.is_set():
            return
        if self.final:
            self.drafted = False
        if self.text != text or self.final:
            self.completed.clear()
            self.finalized.clear()
            self.version += 1
            if self.task:
                self.task.cancel()
            self.task = self.action = None
            self.text, self.window = text, self.desktop.focus()
        self.final, self.end = final, end
        if final:
            self.finalized.set()
        if self.task is None and (final or self.mode != "sequential"):
            self.task = asyncio.create_task(self.run(self.version, text, self.window))

    async def run(self, version, text, window):
        started = now()
        self.route = "local"
        def current():
            return version == self.version and not self.stop.is_set()

        try:
            result = await self.decide(text, window, current)
        except (TimeoutError, httpx.TimeoutException):
            self.action = ("timeout",)
            result = "Gemini timed out"
        except httpx.HTTPStatusError as error:
            result = f"Gemini HTTP {error.response.status_code}"
        except Exception as error:
            result = "Action stopped • " + type(error).__name__
        if current():
            self.completed.set()
            elapsed = round((now() - (self.end or started)) * 1000)
            if self.report:
                self.report(result, self.route, elapsed)

    async def decide(self, text, window, current):
        d = self.desktop
        if not window:
            return "Focus another app before speaking"
        launch = apps.request(normalize_command(text).lower().rstrip(".!?"))
        panel = window == getattr(d, "panel", None)
        if launch or panel or self.drafted or len(text.split()) < 2:
            await self.finalized.wait()
        elif not self.final:
            try:
                await asyncio.wait_for(self.finalized.wait(), .15)
            except TimeoutError:
                pass
        if not current() or window != d.focus():
            return "Focus changed"
        if launch and not self.clicks_only:
            result = await apps.perform(d, launch, window, self.live, current)
            if result != "No unique Start menu match" or panel:
                return result
        if panel:
            return "Focus another app before speaking"

        async def ask(context):
            if not current() or window != d.focus():
                raise RuntimeError("Focus changed")
            self.calls += 1
            self.drafted = True
            return await asyncio.wait_for(self.planner(text, context), 8)

        access = getattr(d, "accessibility", None) if self.mode == "hybrid" else None
        entries = []
        if access:
            frame = self.latest or await d.capture()
            entries = await access.controls(window, frame.size)
        # Capture the input destination before inference, even if the action is unknown.
        context = await d.input_context(window) if self.live and not self.clicks_only else None
        if entries:
            self.route = "controls"
            raw = await ask([name for name, _ in entries])
            if raw == {"action": "image"}:
                entries = []
        if not entries:
            if self.mode != "concurrent":
                await self.finalized.wait()
            if not current():
                return "Cancelled"
            self.route = "vision"
            frame = self.latest or await d.capture()
            raw = await ask(frame)
        await self.finalized.wait()
        if not current() or window != d.focus():
            return "Focus changed"
        action, target = validate(raw, frame.size, entries)
        self.action = action
        kind = action[0]
        if kind == "blocked" or (self.clicks_only and kind != "click"):
            return "No safe single action"
        if kind == "open":
            name = apps.normalize(action[1])
            if not name or f" {name} " not in f" {apps.normalize(text)} ":
                return "Missing spoken app name"
            return await apps.perform(d, action, window, self.live, current)
        if not self.live:
            return "Preview " + kind
        if kind in ("key", "type", "hotkey") and context[0] is None:
            return "Cannot verify keyboard focus"
        if kind == "scroll" and context[1] is None:
            return "Place pointer over the focused window"
        if not await self.valid(window, action, target, frame, context):
            return "Target changed or expired"
        if not current() or window != d.focus():
            return "Focus changed"
        d.send(action, window)
        return "Sent " + kind

    async def valid(self, window, action, target, frame, context):
        d = self.desktop
        if action[0] == "click":
            if target:
                label, original = target
                controls = await d.accessibility.controls(window, frame.size)
                matches = [t for name, t in controls if name.casefold() == label.casefold()]
                if matches != [original]:
                    return False
            fresh = await d.capture()
            return d.owns_point(window, *action[1:]) and unchanged(frame, fresh, *action[1:])
        # Only the destination matters. A blinking caret or clock is harmless.
        after = await d.input_context(window)
        if action[0] == "scroll":
            # Allow small pointer jitter inside the same scroll destination.
            before, pointer = context[1], after[1]
            return (pointer is not None and before[0] == pointer[0] and
                    max(abs(before[1]-pointer[1]), abs(before[2]-pointer[2])) <= 8)
        return context[0] == after[0]
