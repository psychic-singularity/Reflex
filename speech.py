import asyncio
import json
import time

import sounddevice as sd
from websockets.asyncio.client import connect

URL = ("wss://api.deepgram.com/v1/listen?model=nova-3&language=en-US"
       "&encoding=linear16&sample_rate=16000&channels=1&interim_results=true"
       "&endpointing=250&punctuate=false")


async def listen(key, submit, ready=None):
    loop = asyncio.get_running_loop()
    audio = asyncio.Queue(maxsize=50)
    overflow = False

    def push(data):
        nonlocal overflow
        if audio.full():
            overflow = True
        else:
            audio.put_nowait(data)

    def callback(data, frames, timing, status):
        loop.call_soon_threadsafe(push, bytes(data) if not status else None)

    async with connect(URL, additional_headers={"Authorization": "Token " + key}) as ws:
        async def send():
            while True:
                chunk = await audio.get()
                if overflow or chunk is None:
                    raise RuntimeError("Microphone backlog or dropout. Restart the session.")
                await ws.send(chunk)

        async def receive():
            committed = []
            end = None
            async for message in ws:
                event = json.loads(message)
                if event.get("type") != "Results":
                    continue
                alt = event["channel"]["alternatives"][0]
                fragment = alt["transcript"].strip()
                if alt.get("words"):
                    end = start + alt["words"][-1]["end"]
                text = " ".join(committed + [fragment]).strip()
                final = event.get("speech_final", False)
                if text:
                    submit(text, final, end)
                if final:
                    committed.clear()
                    end = None
                elif event.get("is_final") and fragment:
                    committed.append(fragment)
            raise ConnectionError("Speech stream closed")

        with sd.RawInputStream(samplerate=16000, blocksize=800, dtype="int16",
                               channels=1, callback=callback):
            start = time.perf_counter()
            if ready:
                ready()
            print("Listening. Say stop or press F8 to exit.", flush=True)
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(send())
                tasks.create_task(receive())
