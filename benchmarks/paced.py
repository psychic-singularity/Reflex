"""Second run: identical trial function and inputs, paced between trials only."""
import asyncio
import csv
from pathlib import Path
from time import perf_counter

from benchmarks.report import audit
from benchmarks.run75 import CASES, Fixture, httpx, os, read_events, schedule, trial

BASE = Path(__file__).with_name("trials.csv")
OUT = Path("runs/single-action-paced.csv")


def cooldown(row):
    return max(5 * int(row["attempts"]), 30 if "429" in row["provider"].split("|") else 0)


def check_inputs(plan):
    with BASE.open(newline="") as f:
        baseline = list(csv.DictReader(f))
    audit(baseline)
    for (rep, scene, mode), row in zip(plan, baseline):
        events = read_events(CASES[scene][0], rep)
        final, = [e for e in events if e[2]]
        key = (str(rep+1), scene, mode, os.environ["GEMINI_MODEL"], str(round((final[0]-final[3])*1000)))
        if key != tuple(row[k] for k in ("block","scene","mode","model","speech_ms")):
            raise ValueError("Run 1 inputs do not match")
    return baseline


async def main():
    plan = list(schedule())
    baseline = check_inputs(plan)
    rows = []
    if OUT.exists():
        with OUT.open(newline="") as f:
            rows = list(csv.DictReader(f))
    for i, row in enumerate(rows):
        if any(row[k] != baseline[i][k] for k in ("block","scene","mode","model","speech_ms")):
            raise ValueError("Bad checkpoint order")
    if len(rows) == len(plan):
        audit(rows)
        return
    d = Fixture()
    try:
        async with httpx.AsyncClient(timeout=6) as client:
            for rep, scene, mode in plan[len(rows):]:
                delay = cooldown(rows[-1]) if rows else 0
                before = perf_counter()
                await asyncio.sleep(delay)
                waited = round((perf_counter()-before)*1000)
                row = await trial(d, client, rep, scene, mode)
                row["pause_before_ms"] = waited
                with OUT.open("a", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=list(row))
                    if not rows:
                        writer.writeheader()
                    writer.writerow(row)
                rows.append(row)
                print(len(rows), scene, mode, row["outcome"], row["dispatch_ms"], flush=True)
    finally:
        d.close()


if __name__ == "__main__":
    asyncio.run(main())
