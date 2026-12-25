import argparse
import asyncio
from ctypes import wintypes
import ctypes
import os
from pathlib import Path
import threading
from time import perf_counter

import httpx
from dotenv import load_dotenv
from PIL import Image

from agent import Agent
from planner import next_action, provider_config, warm_planner
from speech import listen

user = ctypes.windll.user32
user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
user.GetForegroundWindow.restype = ctypes.c_void_p

_CAPTURE = threading.local()

_ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", _ULONG_PTR)]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", _ULONG_PTR)]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUT_UNION)]


_VK = {
    "enter": 0x0D, "tab": 0x09, "escape": 0x1B, "backspace": 0x08,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "home": 0x24, "end": 0x23, "win": 0x5B,
    "ctrl": 0x11, "alt": 0x12, "shift": 0x10,
}


def _send_inputs(items):
    array = (_INPUT * len(items))(*items)
    sent = user.SendInput(len(items), array, ctypes.sizeof(_INPUT))
    if sent != len(items):
        raise RuntimeError("SendInput failed")


def _key_event(vk, up=False):
    flags = 0x0002 if up else 0  # KEYEVENTF_KEYUP
    return _INPUT(type=1, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags)))


def _unicode_events(char):
    code = ord(char)
    return (
        _INPUT(type=1, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=code, dwFlags=0x0004))),
        _INPUT(type=1, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=code, dwFlags=0x0006))),
    )


def _vk_for(name):
    if name in _VK:
        return _VK[name]
    if len(name) == 1 and name.isascii() and name.isalnum():
        return ord(name.upper())
    raise ValueError("Unsupported key: " + name)


def grab():
    import mss
    screen = getattr(_CAPTURE, "screen", None)
    if screen is None:
        screen = mss.mss()
        _CAPTURE.screen = screen
    region = (screen.monitors[1] if len(screen.monitors) == 2 else
              {"left": 0, "top": 0, "width": user.GetSystemMetrics(0),
               "height": user.GetSystemMetrics(1)})
    raw = screen.grab(region)
    return Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")


class Desktop:
    def __init__(self):
        from accessibility import Accessibility
        self.accessibility = Accessibility()

    async def input_context(self, window):
        focused = await self.accessibility.focused_id()
        point = wintypes.POINT()
        pointer = None
        if user.GetCursorPos(ctypes.byref(point)) and self.owns_point(window, point.x, point.y):
            pointer = (user.WindowFromPoint(point), point.x, point.y)
        return focused, pointer

    def owns_point(self, window, x, y):
        from accessibility import belongs_to
        return belongs_to(window, x, y)

    def focus(self):
        return user.GetForegroundWindow()

    async def capture(self):
        return await asyncio.to_thread(grab)

    def send(self, action, window):
        if user.GetAsyncKeyState(0x77) or self.focus() != window:
            raise RuntimeError("Input interrupted")
        kind, value, *rest = action
        if kind == "click":
            if not user.SetCursorPos(int(value), int(rest[0])):
                raise RuntimeError("SetCursorPos failed")
            _send_inputs([
                _INPUT(type=0, union=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=0x0002))),  # LEFTDOWN
                _INPUT(type=0, union=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=0x0004))),  # LEFTUP
            ])
        elif kind == "scroll":
            delta = (int(value) * 120) & 0xFFFFFFFF
            _send_inputs([
                _INPUT(type=0, union=_INPUT_UNION(mi=_MOUSEINPUT(mouseData=delta, dwFlags=0x0800))),
            ])
        elif kind == "key":
            vk = _vk_for(value)
            _send_inputs([_key_event(vk, False), _key_event(vk, True)])
        elif kind == "hotkey":
            vks = [_vk_for(k) for k in value]
            _send_inputs([_key_event(vk, False) for vk in vks] +
                         [_key_event(vk, True) for vk in reversed(vks)])
        elif kind == "type":
            for char in value:
                if user.GetAsyncKeyState(0x77) or self.focus() != window:
                    raise RuntimeError("Typing interrupted")
                _send_inputs(list(_unicode_events(char)))


async def monitor(agent):
    while not agent.stop.is_set():
        if user.GetAsyncKeyState(0x77):
            agent.stop.set()
        await asyncio.sleep(.025)


def model_client(client, get_discarded=None):
    provider, model, key_name = provider_config()
    key = os.environ[key_name]
    def plan(text, context):
        discarded = get_discarded() if get_discarded else None
        return next_action(client, model, key, text, context,
                           provider=provider, discarded=discarded)
    return plan


async def run(args):
    load_dotenv(Path(__file__).with_name(".env"))
    _, _, key_name = provider_config()
    key = os.getenv(key_name)
    voice = os.getenv("DEEPGRAM_API_KEY")
    if not args.command and not voice:
        raise SystemExit("Set DEEPGRAM_API_KEY in .env or use --command")
    if not key:
        raise SystemExit(f"Set {key_name} in .env")
    print("LIVE INPUT" if args.live else "Preview only", "Focus the target within 3 seconds.")
    async with httpx.AsyncClient(timeout=8, limits=httpx.Limits(keepalive_expiry=120)) as client:
        warm = asyncio.create_task(warm_planner(client))
        await asyncio.sleep(3)
        await warm
        def report(result, route, ms):
            print(f"{result} • {route} • {ms} ms", flush=True)

        agent = Agent(Desktop(), None, args.mode, args.live, report,
                      local_fast=(args.mode == "hybrid"))
        agent.planner = model_client(client, lambda: agent.discarded_draft)
        jobs = [asyncio.create_task(monitor(agent))]
        if args.mode != "sequential":
            jobs.append(asyncio.create_task(agent.observe()))
        if args.command:
            async def once():
                agent.submit(args.command, True, perf_counter())
                if agent.task is None:
                    return
                await agent.task
            jobs.append(asyncio.create_task(once()))
        else:
            jobs.append(asyncio.create_task(listen(voice, agent.submit)))
        try:
            done, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
            for job in done:
                job.result()
        finally:
            if agent.task:
                jobs.append(agent.task)
            for job in jobs:
                job.cancel()
            await asyncio.gather(*jobs, return_exceptions=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["sequential", "concurrent", "hybrid"], default="hybrid")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--command", help="One instruction without microphone input")
    try:
        asyncio.run(run(parser.parse_args()))
    except KeyboardInterrupt:
        pass
