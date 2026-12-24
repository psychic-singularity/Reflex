import argparse
import asyncio
import browser_actions
import ctypes
import os
from pathlib import Path
from time import perf_counter

import httpx
from dotenv import load_dotenv
from PIL import Image

from agent import Agent
from brain import locate
from planner import next_action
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
    def __init__(self, hybrid=False):
        if hybrid:
            from accessibility import Accessibility
            self.accessibility = Accessibility()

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
            if value == "back":
                gui.hotkey("alt", "left")
            else:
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


async def run(args):
    load_dotenv(Path(__file__).with_name(".env"))
    key = os.getenv("GEMINI_API_KEY")
    voice = os.getenv("DEEPGRAM_API_KEY")
    if not args.command and not voice:
        raise SystemExit("Set DEEPGRAM_API_KEY in .env or use --command")
    if getattr(args, "planner", False) and not key:
        raise SystemExit("Set GEMINI_API_KEY in .env to enable the planner")
    if not key:
        print("No Gemini key. Cloud vision fallback disabled.")
    if args.live:
        import pyautogui
    print("LIVE INPUT" if args.live else "Preview only", "Focus the target within 3 seconds.")
    await asyncio.sleep(3)
    async with httpx.AsyncClient(timeout=6) as client:
        async def interpret(text):
            return await browser_actions.interpret(client, os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
                                                   os.environ["GEMINI_API_KEY"], text)

        async def vision(text, image, stream):
            if not key:
                return ("skip",)
            return await locate(client, os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
                                key, text, image, stream)

        async def planner(goal, image, history):
            return await next_action(client, os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
                                     key, goal, image, history)

        agent = Agent(Desktop(args.mode == "hybrid"), vision, args.mode, args.live,
                      interpret=interpret if key and args.mode == "hybrid" else None,
                      planner=planner if key and getattr(args, "planner", False) else None)
        jobs = [asyncio.create_task(agent.execute()), asyncio.create_task(monitor(agent))]
        if args.mode != "sequential":
            jobs.append(asyncio.create_task(agent.observe()))
        if args.command:
            async def once():
                agent.submit(args.command, True, perf_counter())
                if agent.task is None:
                    return
                await agent.task
                if agent.action:
                    await agent.completed.wait()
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
    parser.add_argument("--planner", action="store_true", help="Screen-grounded multi-step tasks; requires Gemini")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--command", help="One instruction without microphone input")
    try:
        asyncio.run(run(parser.parse_args()))
    except KeyboardInterrupt:
        pass
