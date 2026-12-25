import asyncio
import json
import os
import time

import sounddevice as sd
from websockets.asyncio.client import connect

URL = ("wss://api.deepgram.com/v1/listen?model=nova-3&language=en-US"
       "&encoding=linear16&sample_rate=16000&channels=1&interim_results=true"
       "&endpointing=250&punctuate=false")


def stream_url():
    host = os.getenv("DEEPGRAM_HOST", "api.deepgram.com").strip() or "api.deepgram.com"
    model = os.getenv("DEEPGRAM_MODEL", "nova-3").strip() or "nova-3"
    if model.lower().startswith("flux"):
        eager = os.getenv("DEEPGRAM_EAGER_EOT", "0.4").strip() or "0.4"
        eot = os.getenv("DEEPGRAM_EOT", "0.5").strip() or "0.5"
        return (f"wss://{host}/v2/listen?model={model}"
                f"&encoding=linear16&sample_rate=16000"
                f"&eager_eot_threshold={eager}&eot_threshold={eot}"), True
    endpointing = os.getenv("DEEPGRAM_ENDPOINTING", "250").strip() or "250"
    url = URL.replace("api.deepgram.com", host).replace("model=nova-3", f"model={model}")
    if endpointing != "250":
        url = url.replace("endpointing=250", f"endpointing={endpointing}")
    return url, False


def flux_ready(event):
    """Confidence hint for speculative drafting on Deepgram Flux events."""
    words = event.get("words") or []
    if len(words) < 2 or event.get("event") not in {"Update", "StartOfTurn", "EagerEndOfTurn"}:
        return False
    confidence = [w.get("confidence", 0) for w in words]
    return (event.get("end_of_turn_confidence", 0) >= 0.10
            and confidence[-1] >= 0.55
            and sum(confidence) / len(confidence) >= 0.80)


async def listen(key, submit, ready=None):
    url, is_flux = stream_url()
    blocksize = 640 if is_flux else 320  # 40 ms Flux / 20 ms Nova-3 at 16 kHz
    loop = asyncio.get_running_loop()
    audio = asyncio.Queue(maxsize=100)
    overflow = False

    def push(data):
        nonlocal overflow
        if audio.full():
            overflow = True
        else:
            audio.put_nowait(data)

    def callback(data, frames, timing, status):
        loop.call_soon_threadsafe(push, bytes(data) if not status else None)

    async with connect(url, additional_headers={"Authorization": "Token " + key},
                       open_timeout=20) as ws:
        if is_flux:
            handshake = json.loads(await asyncio.wait_for(ws.recv(), 8))
            if handshake.get("type") != "Connected":
                raise RuntimeError("Flux handshake failed")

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
                if is_flux:
                    if event.get("type") == "Error":
                        raise RuntimeError("Flux error " + str(event.get("code", "")))
                    kind = event.get("event")
                    if not kind:
                        continue
                    words = event.get("words") or []
                    if words:
                        end = start + words[-1]["end"]
                    text = event.get("transcript", "").strip()
                    if kind == "EndOfTurn" and text:
                        submit(text, True, end)
                        end = None
                    elif text and flux_ready(event):
                        submit(text, False, end)
                    continue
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

        with sd.RawInputStream(samplerate=16000, blocksize=blocksize, dtype="int16",
                               channels=1, callback=callback):
            start = time.perf_counter()
            if ready:
                ready()
            print("Listening. Say stop or press F8 to exit.", flush=True)
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(send())
                tasks.create_task(receive())
