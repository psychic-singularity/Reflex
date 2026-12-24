"""Collect real-time speech events once per clip and block. No microphone input."""
import asyncio
from pathlib import Path
import json
import os
from time import perf_counter as now
from unittest.mock import patch
import wave

from dotenv import load_dotenv
import speech

ROOT = Path("runs/paired75")
load_dotenv(".env")


async def trace(clip):
    with wave.open(str(ROOT / (clip + ".wav"))) as wav:
        assert wav.getparams()[:3] == (1, 2, 16000)
        raw = wav.readframes(wav.getnframes()) + bytes(32000*2)
    events = []
    finished = asyncio.Event()

    class Source:
        def __init__(self, callback, **kwargs):
            self.callback = callback

        def __enter__(self):
            self.worker = asyncio.create_task(self.feed())

        async def feed(self):
            for i in range(0, len(raw), 1600):
                await asyncio.sleep(max(0, start + (i+1600)/32000 - now()))
                self.callback(raw[i:i+1600], 800, None, False)
            finished.set()

        def __exit__(self, *args):
            self.worker.cancel()

    def ready():
        nonlocal start
        start = now()

    def submit(text, final, end):
        events.append([now()-start, text, final, end-start if end else None])

    start = None
    with patch.object(speech.sd, "RawInputStream", Source):
        job = asyncio.create_task(speech.listen(os.environ["DEEPGRAM_API_KEY"], submit, ready))
        done = asyncio.create_task(finished.wait())
        try:
            await asyncio.wait([job,done], timeout=18, return_when=asyncio.FIRST_COMPLETED)
            if job.done():
                job.result()
            if not done.done():
                raise TimeoutError()
        finally:
            job.cancel()
            done.cancel()
            await asyncio.gather(job, done, return_exceptions=True)
    return events


async def collect(clips=('color','correction','seven')):
    for repeat in range(5):
        for clip in clips:
            path = ROOT / f"{clip}-{repeat}.json"
            if path.exists():
                continue
            data = await trace(clip)
            print(clip, repeat, data, flush=True)
            path.write_text(json.dumps(data))


if __name__ == "__main__":
    asyncio.run(collect())
