"""Interactive Windows voice controller. Starts with microphone and input off."""
import asyncio
import ctypes.wintypes
import os
from pathlib import Path
import tkinter as tk
from apps import installed
from planner import provider_config, warm_planner
from main import Agent, Desktop, model_client, httpx, listen, load_dotenv, user

load_dotenv(Path(__file__).with_name(".env"))


class PanelDesktop(Desktop):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel

    async def capture(self):
        # Keep transcript and status updates out of model context and pixel checks.
        image = await super().capture()
        rect = ctypes.wintypes.RECT()
        if user.GetWindowRect(ctypes.c_void_p(self.panel), ctypes.byref(rect)):
            image.paste("black", (rect.left, rect.top, rect.right, rect.bottom))
        return image

    def send(self, action, window):
        if self.panel == window or (action[0] == "click" and
                                    not self.owns_point(window, *action[1:])):
            raise RuntimeError("Focus changed")
        super().send(action, window)


async def run():
    root = tk.Tk()
    root.title("Reflex | Voice control")
    root.attributes("-topmost", True)
    root.geometry(f"+{max(0,root.winfo_screenwidth()-535)}+55")
    root.configure(bg="#102034", padx=16, pady=10)
    root.resizable(False, False)
    active = asyncio.Event()
    quit_now = asyncio.Event()
    live_input = False

    def start(live):
        nonlocal live_input
        live_input = live
        active.set()
    root.protocol("WM_DELETE_WINDOW", quit_now.set)

    def line(text, size=10):
        label = tk.Label(root, text=text, font=("Segoe UI", size), bg="#102034",
                         fg="#e1ecfa", anchor="w")
        label.pack(fill="x", pady=2)
        return label

    status = line("Paused • microphone off", 14)
    info = line("Press Preview or Start live, then focus your app.")
    heard = line("Waiting for speech")
    heard.configure(wraplength=455, justify="left")
    line("Deepgram receives audio. The selected planner receives speech text, UI labels or screenshots.")
    line("F8 or “stop” ends listening.")
    button = tk.Button(root, text="Preview", font=("Segoe UI", 11), command=lambda: start(False))
    button.pack(fill="x", pady=5)
    live_button = tk.Button(root, text="Start live", font=("Segoe UI", 11),
                            command=lambda: start(True))
    live_button.pack(fill="x", pady=5)
    root.update()
    desktop = PanelDesktop(int(root.frame(), 16))

    async def ui():
        while not quit_now.is_set():
            root.update()
            await asyncio.sleep(.025)

    def report(result, route, ms):
        duration = f"  •  {ms} ms" if ms is not None else ""
        info.config(text=f"{result}  •  {route.upper()}{duration}")

    async with httpx.AsyncClient(timeout=8, limits=httpx.Limits(keepalive_expiry=120)) as client:
        async def session():
            try:
                _, _, key_name = provider_config()
            except ValueError as error:
                info.config(text=str(error))
                return
            if not os.getenv("DEEPGRAM_API_KEY") or not os.getenv(key_name):
                info.config(text="Missing API key. Update .env and restart.")
                return
            agent = Agent(desktop, None, "hybrid", live_input, report, local_fast=True)
            agent.planner = model_client(client, lambda: agent.discarded_draft)
            live_button.config(state="disabled")
            button.config(text="Pause", command=agent.stop.set)
            status.config(text="Connecting… switch to your app", fg="#ffd180")
            info.config(text="Wait for Listening before speaking.")
            user.GetAsyncKeyState(0x77)

            def submit(text, final, end):
                heard.config(text=("Heard • " if final else "Hearing • ") + text[:100])
                if final and not (agent.text == text and agent.completed.is_set() and not agent.final):
                    info.config(text="Checking command…")
                agent.submit(text, final, end)

            def ready():
                mode = "LIVE" if agent.live else "PREVIEW"
                status.config(text=f"Listening  •  {mode}", fg="#70ebbf")
                info.config(text="Say your task. F8 or stop pauses listening.")

            async def guard():
                while not agent.stop.is_set() and not quit_now.is_set():
                    if user.GetAsyncKeyState(0x77):
                        agent.stop.set()
                    await asyncio.sleep(.025)

            warm = asyncio.create_task(warm_planner(client))
            jobs = [asyncio.create_task(job) for job in (
                listen(os.environ["DEEPGRAM_API_KEY"], submit, ready),
                agent.observe(), guard())]
            try:
                done, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
                for job in done:
                    job.result()
            finally:
                warm.cancel()
                agent.stop.set()
                status.config(text="Stopping…", fg="#ffd180")
                if agent.task:
                    jobs.append(agent.task)
                for job in jobs:
                    job.cancel()
                await asyncio.gather(*jobs, warm, return_exceptions=True)
                live_button.config(state="normal")
                button.config(text="Preview", command=lambda: start(False))
                status.config(text="Paused • microphone off", fg="white")

        preload = asyncio.create_task(asyncio.to_thread(installed))
        pump = asyncio.create_task(ui())
        try:
            while not quit_now.is_set():
                if active.is_set():
                    active.clear()
                    try:
                        await session()
                    except Exception as error:
                        info.config(text=f"Stopped • {type(error).__name__} • press Preview or Start live to retry")
                await asyncio.sleep(.05)
        finally:
            pump.cancel()
            root.destroy()


if __name__ == "__main__":
    asyncio.run(run())
