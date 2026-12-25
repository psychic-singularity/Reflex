"""Opt-in microphone -> Gemini -> real global click on disposable native controls."""
import asyncio
import ctypes
import json
import traceback
import os
import sys
import wave
from unittest.mock import patch
from pathlib import Path
from time import perf_counter as now
import tkinter as tk
import pyautogui

from PIL import Image, ImageGrab
from main import Agent, Desktop, model_client, httpx, load_dotenv, user
from speech import listen
from apps import request_focus
from benchmarks.fixture import Fixture

OUT = Path("runs/voice-e2e.jsonl")


async def main():
    load_dotenv(".env")
    root = tk.Tk()
    root.title("Reflex voice latency test")
    root.geometry("710x170+0+350")
    label = tk.Label(root, text="Press Start when ready. F8 stops.", font=("Segoe UI",16))
    label.pack(pady=10)
    start = asyncio.Event()
    tk.Button(root, text="Start microphone test", command=start.set).pack()
    root.update()
    fixture = Fixture()
    recorded = "--recorded" in sys.argv
    trials = [("label","Click seven", "7"), ("label","Click eight","8"),
              ("motion","Click seven","7"), ("label","Click seven, wait, click eight","8"),
              ("label","Click seven","7"), ("motion","Click eight","8")]
    if recorded:
        repeats = 1 if "--three" in sys.argv else 3
        trials = [(scene,clip,expected) for _ in range(repeats) for scene,clip,expected in
                  [("label","seven","7"),("motion","seven","7"),("label","correction","8")]]
    run_id = str(int(now()*1000))
    active = True
    async def pump():
        while active:
            root.update()
            await asyncio.sleep(.015)
    ui = asyncio.create_task(pump())
    class Safe(Desktop):
        def __init__(self):
            super().__init__()
            self.sent = None
        def focus(self):
            # Never plan from another application's UI map.
            actual = super().focus()
            return actual if actual == fixture.h else None
        async def capture(self):
            # Only this synthetic window can reach Gemini.
            image = Image.new("RGB",(user.GetSystemMetrics(0),user.GetSystemMetrics(1)))
            image.paste(ImageGrab.grab(window=fixture.h).convert("RGB"),(0,0))
            return image
        def send(self, action, window):
            if window != fixture.h or action[0] != "click":
                raise RuntimeError("Fixture clicks only")
            point = ctypes.wintypes.POINT(*action[1:])
            child = user.ChildWindowFromPoint(fixture.h, point)
            if child not in fixture.buttons:
                raise RuntimeError("Outside fixture " + str(action) + " child " + str(child))
            super().send(action,window)
            self.sent = (now(),fixture.buttons[child])
    try:
        if not recorded:
            await asyncio.wait_for(start.wait(),120)
        desktop = Safe()
        async with httpx.AsyncClient(timeout=8, limits=httpx.Limits(keepalive_expiry=120)) as client:
            from planner import warm_planner
            await warm_planner(client)
            reports = []
            def report(status,route,elapsed):
                reports.append((status,route,elapsed))
            class Probe(Agent):
                async def decide(self,*args):
                    try: return await super().decide(*args)
                    except RuntimeError as error:
                        print("runtime_reason",str(error),flush=True)
                        traceback.print_exc()
                        raise
                async def valid(self,window,action,target,frame,context):
                    ok=await super().valid(window,action,target,frame,context)
                    if not ok: print("guard_rejected", action[0], "mapped",bool(target),
                                     "focus_same",desktop.focus()==window,flush=True)
                    return ok
            requests = []
            lookups = []
            scan = desktop.accessibility.controls
            async def measured_scan(window, size):
                started = now()
                items = await scan(window, size)
                lookups.append([len(items), round((now()-started)*1000)])
                return items
            desktop.accessibility.controls = measured_scan
            async def measured(text, context):
                item = {"route": "controls" if isinstance(context, list) else "vision",
                        "early": not agent.final}
                requests.append(item)
                started = now()
                try:
                    return await model(text, context)
                finally:
                    item["ms"] = round((now()-started)*1000)
            agent = Probe(desktop,measured,"hybrid",True,report,clicks_only=True,
                          local_fast=("--no-local" not in sys.argv))
            model = model_client(client, lambda: agent.discarded_draft)
            armed = False
            final_at = None
            def submit(text,final,end):
                nonlocal final_at
                if armed:
                    if final: final_at = now()
                    agent.submit(text,final,end)
            async def recording(clip):
                import speech
                if "--endpoint150" in sys.argv:
                    speech.URL = speech.URL.replace("endpointing=250", "endpointing=150")
                path = Path("runs/paired75") / (clip + ".wav")
                with wave.open(str(path)) as wav:
                    if wav.getparams()[:3] != (1,2,16000):
                        raise ValueError("Unsupported recording")
                    raw = wav.readframes(wav.getnframes()) + bytes(64000)
                class Source:
                    def __init__(self,callback,**kwargs): self.callback=callback
                    def __enter__(self):
                        self.task=asyncio.create_task(self.feed())
                    async def feed(self):
                        for index in range(0,len(raw),1600):
                            await asyncio.sleep(max(0,origin+(index+1600)/32000-now()))
                            self.callback(raw[index:index+1600],800,None,False)
                        while True:
                            await asyncio.sleep(.05)
                            self.callback(bytes(1600),800,None,False)
                    def __exit__(self,*args): self.task.cancel()
                def ready():
                    nonlocal origin
                    origin=now()
                origin=None
                with patch.object(speech.sd,"RawInputStream",Source):
                    await listen(os.environ["DEEPGRAM_API_KEY"],submit,ready)
            observe=asyncio.create_task(agent.observe())
            mic=None
            try:
                if not recorded:
                    listening=asyncio.Event()
                    mic=asyncio.create_task(listen(os.environ["DEEPGRAM_API_KEY"],submit,listening.set))
                    ready=asyncio.create_task(listening.wait())
                    await asyncio.wait_for(ready,12)
                for index,(scene,phrase,expected) in enumerate(trials):
                    fixture.reset(scene,index)
                    reports.clear()
                    requests.clear()
                    lookups.clear()
                    desktop.sent = None
                    final_at = None
                    agent.completed.clear()
                    request_focus(fixture.h)
                    await asyncio.sleep(.5)
                    if desktop.focus()!=fixture.h:
                        await desktop.accessibility.focus_window(fixture.h,lambda:True)
                        await asyncio.sleep(.2)
                    if desktop.focus()!=fixture.h:
                        user.SetWindowPos(ctypes.c_void_p(fixture.h), ctypes.c_void_p(-1), 0,0,0,0, 0x13)
                        await asyncio.sleep(.15)
                        if desktop.owns_point(fixture.h, 10,90):
                            pyautogui.click(10,90)
                            await asyncio.sleep(.2)
                    print("fixture_focus",desktop.focus()==fixture.h,flush=True)
                    label.config(text=f"{index+1}/{len(trials)} • {phrase}")
                    armed = True
                    deadline = now()+18 if recorded else now()+35
                    calls = agent.calls
                    if recorded:
                        mic=asyncio.create_task(recording(phrase))
                    while now()<deadline and not agent.completed.is_set() and not agent.stop.is_set():
                        if mic.done(): mic.result()
                        if user.GetAsyncKeyState(0x77): agent.stop.set()
                        await asyncio.sleep(.02)
                    armed = False
                    if recorded:
                        mic.cancel()
                        await asyncio.gather(mic,return_exceptions=True)
                    sent = desktop.sent
                    await asyncio.sleep(.15)
                    checked = [name for handle,name in fixture.buttons.items()
                               if user.SendMessageW(handle,0xf0,0,0)]
                    row = dict(run_id=run_id,requests=requests,lookups=lookups,trial=index+1,source="recorded" if recorded else "microphone",scene=scene,expected=expected,
                        outcome=("correct" if sent and checked == [expected] and sent[1] == expected
                                 else "wrong" if sent else "no_action"),
                        dispatch_ms=round((sent[0]-agent.end)*1000) if sent and agent.end else None,
                        stt_ms=round((final_at-agent.end)*1000) if final_at and agent.end else None,
                        post_final_ms=round((sent[0]-final_at)*1000) if sent and final_at else None,
                        calls=agent.calls-calls,status=reports[-1][0] if reports else "no final command",
                        route=reports[-1][1] if reports else None)
                    with OUT.open("a",encoding="utf8") as output: output.write(json.dumps(row)+"\n")
                    print(json.dumps(row),flush=True)
                    if agent.task:
                        agent.task.cancel()
                        await asyncio.gather(agent.task,return_exceptions=True)
                    agent.completed.clear()
                    if agent.stop.is_set(): break
                    label.config(text=f"Result: {row['outcome']} • {row['dispatch_ms']} ms")
                    await asyncio.sleep(2)
            finally:
                agent.stop.set()
                jobs=([mic] if mic else [])+[observe]+([agent.task] if agent.task else [])
                for job in jobs: job.cancel()
                await asyncio.gather(*jobs,return_exceptions=True)
    finally:
        active=False
        ui.cancel()
        fixture.close()
        root.destroy()


if __name__ == "__main__":
    asyncio.run(main())
