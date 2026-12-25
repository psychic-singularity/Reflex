"""Opt-in live smoke test for a clean Calculator and the local voice.html page."""
import asyncio
import ctypes
import os
import sys
from time import perf_counter as now
from main import Agent, Desktop, load_dotenv, monitor, user
import tkinter as tk
import pyautogui
from speech import listen

load_dotenv('.env')
calc,edge=map(int,sys.argv[1:3])

def title(h):
    buf=ctypes.create_unicode_buffer(256)
    user.GetWindowTextW(h,buf,256)
    return buf.value

def result(d,h):
    if h==edge:
        return title(h).startswith('Reflex voice lab 5')
    access=d.accessibility
    u,c=access.u,access.client
    root=c.ElementFromHandle(h)
    e=root.FindFirst(u.TreeScope_Descendants,c.CreatePropertyCondition(u.UIA_AutomationIdPropertyId,'CalculatorResults'))
    return e.CurrentName if e else ''

class Safe(Desktop):
    sent=None
    def send(self,action,window):
        if (self.sent or window!=self.h or action!=('click',*self.expected.center)
            or not self.owns_point(window,*action[1:]) or title(window)!=self.title):
            raise RuntimeError('Unexpected target, disarmed')
        super().send(action,window)
        self.sent=now()

async def run():
    root=tk.Tk()
    root.overrideredirect(True)
    root.attributes('-topmost',True)
    root.geometry('820x155+400+35')
    root.config(bg='#112235')
    label=tk.Label(root,font=('Segoe UI',18),fg='white',bg='#112235')
    label.pack(pady=12)
    start=asyncio.Event()
    button=tk.Button(root,text='Start',command=start.set,font=('Segoe UI',14),width=18)
    button.pack()
    async def ui():
        while True:
            root.update()
            if user.GetAsyncKeyState(0x77):
                main.cancel()
            await asyncio.sleep(.02)
    main=asyncio.current_task()
    pump=asyncio.create_task(ui())
    try:
        for h,name,word,digit in [(calc,'Calculator','seven','7'),(edge,'Edge','five','5')]:
            if not h:continue
            d=Safe()
            d.h=h
            d.title=title(h)
            if not (d.title=='Calculator' if h==calc else d.title.startswith('Reflex voice lab')):
                print(name,'unexpected title');continue
            start.clear()
            label.config(text=f'{name}   |   Press Start when ready   •   F8 exits',bg='#112235')
            button.config(state='normal',text='Start')
            await asyncio.wait_for(start.wait(),120)
            button.config(state='disabled',text='F8 to stop')
            label.config(text='Checking the target…')
            user.SetForegroundWindow(h)
            await asyncio.sleep(.6)
            cmd='click '+word
            for _ in range(4):
                entries = await d.accessibility.controls(h,(user.GetSystemMetrics(0),user.GetSystemMetrics(1)))
                matches = [target for label,target in entries if label.casefold() in (word, digit)]
                d.expected = matches[0] if len(matches) == 1 else None
                if d.expected:break
                await asyncio.sleep(.2)
            async def confirmed():
                return await asyncio.get_running_loop().run_in_executor(d.accessibility.worker,result,d,h)
            if d.focus()!=h or not d.expected or not d.owns_point(h,*d.expected.center) or (await confirmed())!=('Display is 0' if h==calc else False):
                print(name,'preflight failed',d.focus(),d.expected)
                label.config(text='Window or target unavailable. Skipping.')
                await asyncio.sleep(2)
                continue
            async def disabled(text, labels):
                if isinstance(labels, list):
                    ids = [i for i, label in enumerate(labels) if label.casefold() in (word, digit)]
                    if len(ids) == 1:
                        return {"action":"click", "id":ids[0]}
                return {"action":"blocked"}
            a=Agent(d,disabled,'hybrid',True,clicks_only=True)
            final_at=None
            armed=False
            def submit(text,final,end):
                nonlocal final_at
                text=text.lower().strip().rstrip('.!?')
                if text=='stop':
                    a.stop.set()
                elif armed and not final_at and end and text in (cmd,'click '+digit):
                    if final:
                        final_at=now()
                        label.config(text='Command received…')
                    a.submit(text,final,end)
                elif final and not final_at:
                    print(name,'unmatched speech')
                    label.config(text=f'Please repeat “Click {word}”')
            async def mic():
                nonlocal armed
                await asyncio.sleep(1.8)
                armed=True
                label.config(text=f'{name}   |   Listening — say “Click {word}” now',bg='#06754d')
            jobs=[asyncio.create_task(x) for x in (listen(os.environ['DEEPGRAM_API_KEY'],submit),a.observe(),a.completed.wait(),a.stop.wait())]
            cue=asyncio.create_task(mic())
            try:
                done,_=await asyncio.wait(jobs,timeout=32,return_when=asyncio.FIRST_COMPLETED)
                for j in done:j.result()
            finally:
                jobs.append(cue)
                if a.task:jobs.append(a.task)
                for j in jobs:j.cancel()
                await asyncio.gather(*jobs,return_exceptions=True)
            if a.stop.is_set():return
            if not d.sent:
                print(name,'no dispatch')
                label.config(text='No click sent')
            else:
                ok=False
                while now()-d.sent<2:
                    if await confirmed()==('Display is 7' if h==calc else True):
                        ok=True
                        break
                    await asyncio.sleep(.025)
                print(name,'confirmed',ok,'stt_ms',round((final_at-a.end)*1000),'post_final_ms',round((d.sent-final_at)*1000),'dispatch_ms',round((d.sent-a.end)*1000),'confirmation_ms',round((now()-a.end)*1000) if ok else None)
                label.config(text=f'{name} | Click {"verified" if ok else "unverified"} • {round((d.sent-a.end)*1000)} ms')
            await asyncio.sleep(2)
    finally:
        pump.cancel()
        root.destroy()
asyncio.run(run())
