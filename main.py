import argparse
import asyncio
from ctypes import wintypes
import ctypes
import os
from pathlib import Path
from time import perf_counter

import httpx
from dotenv import load_dotenv
from PIL import Image

from agent import Agent
from planner import next_action, provider_config
from speech import listen

user = ctypes.windll.user32
user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
user.GetForegroundWindow.restype = ctypes.c_void_p


def grab():
    import mss
    with mss.mss() as screen:
        raw = screen.grab(screen.monitors[1] if len(screen.monitors)==2 else
                          {"left":0, "top":0, "width":user.GetSystemMetrics(0),
                           "height":user.GetSystemMetrics(1)})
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
        import pyautogui as gui
        gui.PAUSE = 0
        if user.GetAsyncKeyState(0x77) or self.focus() != window:
            raise RuntimeError("Input interrupted")
        kind, value, *rest = action
        if kind == "click":
            gui.click(value, rest[0])
        elif kind == "scroll":
            gui.scroll(value)
        elif kind == "key":
            gui.press(value)
        elif kind == "hotkey":
            gui.hotkey(*value)
        elif kind == "type":
            for char in value:
                if user.GetAsyncKeyState(0x77) or self.focus() != window:
                    raise RuntimeError("Typing interrupted")
                if char.isupper():
                    gui.hotkey("shift", char.lower())
                else:
                    gui.write(char)


async def monitor(agent):
    while not agent.stop.is_set():
        if user.GetAsyncKeyState(0x77):
            agent.stop.set()
        await asyncio.sleep(.025)


def model_client(client):
    provider, model, key_name = provider_config()
    key = os.environ[key_name]
    return lambda text, context: next_action(client, model, key, text, context, provider=provider)


async def run(args):
    load_dotenv(Path(__file__).with_name(".env"))
    _, _, key_name = provider_config()
    key = os.getenv(key_name)
    voice = os.getenv("DEEPGRAM_API_KEY")
    if not args.command and not voice:
        raise SystemExit("Set DEEPGRAM_API_KEY in .env or use --command")
    if not key:
        raise SystemExit(f"Set {key_name} in .env")
    if args.live:
        import pyautogui
    print("LIVE INPUT" if args.live else "Preview only", "Focus the target within 3 seconds.")
    await asyncio.sleep(3)
    async with httpx.AsyncClient(timeout=6) as client:
        def report(result, route, ms):
            print(f"{result} • {route} • {ms} ms", flush=True)

        agent = Agent(Desktop(), model_client(client), args.mode, args.live, report)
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
