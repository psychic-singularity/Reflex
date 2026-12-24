"""Interactive Windows voice controller. Starts with microphone and input off."""
import asyncio
import browser_actions
import os
from pathlib import Path
import tkinter as tk
from apps import installed
from brain import local
from planner import next_action

from main import Agent, Desktop, httpx, listen, load_dotenv, locate, user

load_dotenv(Path(__file__).with_name(".env"))


class PanelDesktop(Desktop):
    def __init__(self, panel):
        super().__init__(True)
        self.panel = panel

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
    live = tk.BooleanVar()
    cloud = tk.BooleanVar()
    tasks = tk.BooleanVar()
    root.protocol("WM_DELETE_WINDOW", quit_now.set)

    def line(text, size=10):
        label = tk.Label(root, text=text, font=("Segoe UI", size), bg="#102034",
                         fg="#e1ecfa", anchor="w")
        label.pack(fill="x", pady=2)
        return label

    status = line("Paused • microphone off", 14)
    info = line("Choose a mode, press Start, then focus your app.")
    heard = line("Waiting for speech")
    heard.configure(wraplength=455, justify="left")
    settings = tk.Frame(root, bg="#102034")
    settings.pack(fill="x")
    for text, flag in [("Live clicks and typing", live),
                       ("Gemini fallback", cloud), ("Multi-step tasks", tasks)]:
        tk.Checkbutton(settings, text=text, variable=flag, font=("Segoe UI", 10),
                       fg="white", bg="#102034", selectcolor="#215572").pack(side="left")
    line("Audio goes to Deepgram. Gemini sends the full primary display.")
    line("F8 or “stop” ends listening.")
    button = tk.Button(root, text="Start", font=("Segoe UI", 11), command=active.set)
    button.pack(fill="x", pady=5)
    root.update()
    preload = asyncio.create_task(asyncio.to_thread(installed))
    desktop = PanelDesktop(int(root.frame(), 16))

    async def ui():
        while not quit_now.is_set():
            root.update()
            await asyncio.sleep(.025)

    def report(result, route, ms):
        duration = f"  •  {ms} ms" if ms is not None else ""
        info.config(text=f"{result}  •  {route.upper()}{duration}")

    async with httpx.AsyncClient(timeout=6) as client:
        async def interpret(text):
            return await browser_actions.interpret(client, os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
                                                   os.environ["GEMINI_API_KEY"], text)

        async def vision(text, image, stream):
            return await locate(client, os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
                                os.environ["GEMINI_API_KEY"], text, image, stream)

        async def planner(goal, image, history):
            return await next_action(client, os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
                                     os.environ["GEMINI_API_KEY"], goal, image, history)

        async def session():
            if not os.getenv("DEEPGRAM_API_KEY") or ((cloud.get() or tasks.get()) and not os.getenv("GEMINI_API_KEY")):
                info.config(text="Missing API key. Update .env and restart.")
                return
            if live.get():
                import pyautogui
            agent = Agent(desktop, vision if cloud.get() else None, "hybrid", live.get(), report,
                          interpret if cloud.get() else None,
                          planner=planner if tasks.get() else None)
            for widget in settings.winfo_children():
                widget.config(state="disabled")
            button.config(text="Pause", command=agent.stop.set)
            status.config(text="Connecting… switch to your app", fg="#ffd180")
            info.config(text="Wait for Listening before speaking.")
            user.GetAsyncKeyState(0x77)

            def submit(text, final, end):
                heard.config(text=("Heard • " if final else "Hearing • ") + text[:100])
                if desktop.focus() == desktop.panel and text.lower() != "stop":
                    parsed = local(text)
                    if not browser_actions.needs_interpretation(text, parsed) and (not parsed or (parsed[0] not in ("open", "calculate") and
                                      not (parsed[0] == "browser" and parsed[1]))):
                        if agent.task:
                            agent.task.cancel()
                        agent.version += 1
                        agent.ready.clear()
                        agent.text = ""
                        info.config(text="Focus another app before speaking.")
                        return
                agent.submit(text, final, end)

            def ready():
                mode = "LIVE" if agent.live else "PREVIEW"
                status.config(text=f"Listening  •  {mode}", fg="#70ebbf")
                info.config(text="Try “Open a new tab” or “Search for…”")

            async def guard():
                while not agent.stop.is_set() and not quit_now.is_set():
                    if user.GetAsyncKeyState(0x77):
                        agent.stop.set()
                    await asyncio.sleep(.025)

            jobs = [asyncio.create_task(job) for job in (
                listen(os.environ["DEEPGRAM_API_KEY"], submit, ready),
                agent.observe(), agent.execute(), guard())]
            try:
                done, _ = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
                for job in done:
                    job.result()
            finally:
                agent.stop.set()
                status.config(text="Stopping…", fg="#ffd180")
                if agent.task:
                    jobs.append(agent.task)
                for job in jobs:
                    job.cancel()
                await asyncio.gather(*jobs, return_exceptions=True)
                for widget in settings.winfo_children():
                    widget.config(state="normal")
                button.config(text="Start", command=active.set)
                status.config(text="Paused • microphone off", fg="white")

        pump = asyncio.create_task(ui())
        try:
            while not quit_now.is_set():
                if active.is_set():
                    active.clear()
                    try:
                        await session()
                    except Exception as error:
                        info.config(text=f"Stopped • {type(error).__name__} • press Start to retry")
                await asyncio.sleep(.05)
        finally:
            pump.cancel()
            root.destroy()
            await asyncio.gather(preload, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(run())
