"""Paired 5x5x3 benchmark. Run as python -m benchmarks.run75 from the repo."""
import asyncio
import csv
import json
import os
from pathlib import Path
from time import perf_counter as now

from main import Agent, httpx, load_dotenv, locate
from benchmarks.fixture import Fixture
from benchmarks.traces import ROOT

MODES = ("sequential", "concurrent", "hybrid")
CASES = {"label": ("seven", "7"), "motion": ("seven", "7"),
         "color": ("color", "blue"), "correction": ("correction", "8"),
         "moved": ("seven", "7")}
OUT = Path("runs/paired-results.csv")
load_dotenv(".env")


def schedule():
    for rep in range(5):
        for index, scene in enumerate(CASES):
            for offset in range(3):
                yield rep, scene, MODES[(rep+index+offset) % 3]


def read_events(clip, rep):
    events = json.loads((ROOT / f"{clip}-{rep}.json").read_text())
    # No recorded instruction may start programs or touch the real desktop.
    from brain import local
    if any(local(e[1]) not in (None, ("skip",)) for e in events):
        raise ValueError("Unexpected command in audio fixture")
    return events


async def trial(d, client, rep, scene, mode):
    d.reset(scene, rep)
    clip, expected = CASES[scene]
    events = read_events(clip, rep)
    finals = [e for e in events if e[2] and e[3] is not None]
    end = finals[-1][3] if finals else None
    errors, reports, requests = [], [], []
    candidate = False
    model = os.environ["GEMINI_MODEL"]

    async def vision(text, frame, stream):
        began = now()
        request = {"outcome":"cancelled"}
        requests.append(request)
        try:
            result = await locate(client, model, os.environ["GEMINI_API_KEY"], text, frame, stream)
            request["outcome"] = result[0]
            return result
        except Exception as ex:
            status = getattr(getattr(ex, "response", None), "status_code", None)
            request["outcome"] = str(status or type(ex).__name__)
            errors.append(request["outcome"])
            raise
        finally:
            request["ms"] = round((now()-began)*1000)

    class Probe(Agent):
        async def plan(self, version, text, immediate):
            nonlocal candidate
            await super().plan(version, text, immediate)
            # Inject the same change after a coordinate exists but before validation.
            if scene == "moved" and self.action and self.action[0] == "click" and not d.moved:
                candidate = d.buttons.get(d.at(*self.action[1:])) == expected
                d.move()

    def report(status, route, elapsed):
        reports.append((status, route, elapsed))

    agent = Probe(d, vision, mode, True, report)
    jobs = [asyncio.create_task(agent.execute())]
    if mode != "sequential":
        jobs.append(asyncio.create_task(agent.observe()))
    await asyncio.sleep(.12)
    start = now() - (events[0][0] if events else 0)
    try:
        for at, text, final, word_end in events:
            await asyncio.sleep(max(0, start+at-now()))
            agent.submit(text, final, start+word_end if word_end else None)
        if agent.task and agent.final:
            await asyncio.wait_for(asyncio.shield(agent.task), 12)
            if agent.action:
                await asyncio.wait_for(agent.completed.wait(), 2)
        for job in jobs:
            if job.done():
                job.result()
    except Exception as ex:
        errors.append(type(ex).__name__)
    finally:
        if agent.task:
            jobs.append(agent.task)
        for job in jobs:
            job.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)

    hits = [label for label, t in d.hits]
    latency = round((d.hits[0][1]-start-end)*1000) if end and hits else None
    if hits:
        outcome = "correct" if scene != "moved" and hits == [expected] else "wrong"
    elif scene == "moved" and candidate and reports and reports[-1][0] == "Target changed or expired":
        outcome = "stale_rejected"
    elif not finals:
        outcome = "no_final"
    elif errors:
        outcome = "provider_error"
    elif agent.action and agent.action[0] == "timeout":
        outcome = "timeout"
    elif agent.action and agent.action[0] == "click":
        outcome = "rejected"
    else:
        outcome = "no_action"
    return dict(block=rep+1,scene=scene,mode=mode,model=model,route=agent.route,
                outcome=outcome,hit="|".join(hits),dispatch_ms=latency,
                speech_ms=round((finals[-1][0]-end)*1000) if end else None,
                revisions=agent.version,frames=d.frames,attempts=len(requests),
                cancelled=sum(r["outcome"]=="cancelled" for r in requests),
                provider="|".join(r["outcome"] for r in requests),
                request_ms="|".join(str(r.get("ms","")) for r in requests),
                changed=int(d.moved),candidate=int(candidate),errors="|".join(errors))


async def run():
    plan = list(schedule())
    for rep, scene, mode in plan:
        read_events(CASES[scene][0], rep)
    rows = list(csv.DictReader(OUT.open())) if OUT.exists() else []
    assert [(int(r["block"])-1,r["scene"],r["mode"]) for r in rows] == plan[:len(rows)]
    d = Fixture()
    try:
        async with httpx.AsyncClient(timeout=6) as client:
            for i, (rep, scene, mode) in enumerate(plan[len(rows):],len(rows)+1):
                row = await trial(d,client,rep,scene,mode)
                with OUT.open("a", newline="") as file:
                    writer = csv.DictWriter(file, fieldnames=list(row))
                    if i == 1:
                        writer.writeheader()
                    writer.writerow(row)
                print(i, scene,mode,row["outcome"],row["dispatch_ms"], flush=True)
    finally:
        d.close()


if __name__ == "__main__":
    asyncio.run(run())
