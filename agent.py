"""One cancellable decision per spoken instruction."""
import asyncio
import re
from time import perf_counter as now

import httpx

import apps
from brain import normalize_command, unchanged
from planner import HOTKEYS, KEYS, validate

_GUARD_WORDS = frozenset({
    "and", "then", "after", "before", "wait", "actually", "no", "not",
    "dont", "don't", "never", "instead", "cancel", "stop", "unless", "or",
})

_SPOKEN_DIGITS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}


def normalized_text(text):
    return " ".join(text.strip().casefold().rstrip(".!?").split())


def _norm_label(label):
    text = " ".join(label.casefold().split())
    return _SPOKEN_DIGITS.get(text, text)


def local_match(text, entries=(), *, clicks_only=False):
    """Generic exact-match single action without a model call. Zero app-specific rules."""
    raw = normalize_command(text).strip()
    if not raw or any(ch in raw for ch in (",", ";", "?")):
        return None
    clean = " ".join(raw.casefold().rstrip(".!").split())
    words = clean.split()
    if not words or any(w in _GUARD_WORDS for w in words):
        return None
    click = re.fullmatch(r"(?:click|tap|hit|press) (?:the )?(.+?)(?: button)?", clean)
    if click and entries:
        label = _norm_label(click[1])
        matches = [(name, target) for name, target in entries
                   if _norm_label(name) == label]
        if len(matches) == 1:
            name, target = matches[0]
            return ("click", *target.center), (name, target)
        # Do not guess ambiguous labels; fall through to the model.
        if len(matches) > 1:
            return None
    if clicks_only:
        return None
    scroll = re.fullmatch(r"scroll (up|down)(?: ([1-8]))?", clean)
    if scroll:
        amount = int(scroll[2]) if scroll[2] else 4
        return ("scroll", amount if scroll[1] == "up" else -amount), None
    key = re.fullmatch(r"(?:press|hit) (enter|tab|escape|backspace|left|right|up|down|home|end)", clean)
    if key and key[1] in KEYS:
        return ("key", key[1]), None
    hotkey = re.fullmatch(r"(?:press |hit )?(?:control|ctrl) ([a-z])", clean)
    if hotkey and ("ctrl", hotkey[1]) in HOTKEYS:
        return ("hotkey", ("ctrl", hotkey[1])), None
    if re.fullmatch(r"(?:press |hit )?alt left", clean):
        return ("hotkey", ("alt", "left")), None
    return None


class Agent:
    def __init__(self, desktop, planner, mode, live, report=None, *,
                 clicks_only=False, local_fast=False):
        self.desktop, self.planner, self.mode = desktop, planner, mode
        self.live, self.report, self.clicks_only = live, report, clicks_only
        self.local_fast = local_fast
        self.latest = self.task = self.action = None
        self.version = self.calls = 0
        self.final = False
        self.drafts = 0
        self.draft_text = self.discarded_draft = None
        self.inference = asyncio.Lock()
        self.context_task = self.map_task = None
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
        if self.final or not self.text:
            self.clear_context()
            self.drafts = 0
            self.draft_text = self.discarded_draft = None
            self.window = self.desktop.focus()
        same_intent = (not self.final and self.text and
                       normalized_text(self.text) == normalized_text(text))
        if self.final or (self.text != text and not same_intent):
            if not self.final and self.draft_text:
                self.discarded_draft = self.draft_text
                self.draft_text = None
            self.completed.clear()
            self.finalized.clear()
            self.version += 1
            if self.task:
                self.task.cancel()
            self.task = self.action = None
        self.text = text
        self.final, self.end = final, end
        if final:
            self.finalized.set()
        if self.task is None and (final or self.mode != "sequential"):
            self.task = asyncio.create_task(self.run(self.version, text, self.window))

    def clear_context(self):
        for task in (self.context_task, self.map_task):
            if task:
                if task.done() and not task.cancelled():
                    task.exception()
                else:
                    task.cancel()
        self.context_task = self.map_task = None

    async def read_controls(self, window):
        frame = self.latest or await self.desktop.capture()
        entries = await self.desktop.accessibility.controls(window, frame.size)
        return frame, entries

    async def run(self, version, text, window):
        started = now()
        self.route = "local"
        def current():
            return version == self.version and not self.stop.is_set()

        try:
            result = await self.decide(text, window, current)
        except (TimeoutError, httpx.TimeoutException):
            self.action = ("timeout",)
            result = "Planner timed out"
        except httpx.HTTPStatusError as error:
            result = f"Planner HTTP {error.response.status_code}"
        except Exception as error:
            result = "Action stopped • " + type(error).__name__
        finally:
            if version == self.version:
                self.clear_context()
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
        if launch or panel:
            await self.finalized.wait()
        if not current() or window != d.focus():
            return "Focus changed"
        if launch and not self.clicks_only:
            result = await apps.perform(d, launch, window, self.live, current)
            if result != "No unique Start menu match" or panel:
                return result
        if panel:
            return "Focus another app before speaking"

        if self.mode == "hybrid" and getattr(d, "accessibility", None) and self.map_task is None:
            self.map_task = asyncio.create_task(self.read_controls(window))
        if self.live and not self.clicks_only and self.context_task is None:
            self.context_task = asyncio.create_task(d.input_context(window))
        if len(text.split()) < 2 or self.drafts >= 2:
            await self.finalized.wait()

        # A control query and its image fallback belong to the same draft.
        started = False
        async def ask(context, goal=text):
            nonlocal started
            async with self.inference:
                if not current() or window != d.focus():
                    raise RuntimeError("Focus changed")
                if not started and not self.final:
                    self.drafts += 1
                    self.draft_text = goal
                started = True
                self.calls += 1
                async with asyncio.timeout(8):
                    return await self.planner(goal, context)

        frame = None
        entries = []
        if self.map_task:
            frame, entries = await asyncio.shield(self.map_task)
        direct = (local_match(text, entries, clicks_only=self.clicks_only)
                  if self.local_fast else None)
        if direct is not None:
            self.route = "local"
            action, target = direct
            await self.finalized.wait()
            if not current() or window != d.focus():
                return "Focus changed"
            if action[0] == "click" and frame is None:
                frame = self.latest or await d.capture()
        else:
            if entries:
                self.route = "controls"
                raw = await ask([name for name, _ in entries])
                if raw == {"action": "image"}:
                    frame, entries = None, []
            if not entries:
                if not current():
                    return "Cancelled"
                self.route = "vision"
                frame = self.latest or frame or await d.capture()
                raw = await ask(frame)
            await self.finalized.wait()
            if not current() or window != d.focus():
                return "Focus changed"
            action, target = validate(raw, frame.size, entries)
            # Keep literal casing and spacing when a draft differed only by punctuation/case.
            if (action[0] == "type" and
                    text.strip().rstrip(".!?") != self.text.strip().rstrip(".!?")):
                if not current() or window != d.focus():
                    return "Focus changed"
                raw = await ask([name for name, _ in entries] if entries else frame, self.text)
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
        context = None
        if kind != "click":
            context = await asyncio.shield(self.context_task)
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
                fresh, controls = await asyncio.gather(
                    d.capture(), d.accessibility.controls(window, frame.size))
                matches = [t for name, t in controls if name.casefold() == label.casefold()]
                if matches != [original]:
                    return False
            else:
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
