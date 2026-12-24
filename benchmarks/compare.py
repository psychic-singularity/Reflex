"""Offline audit and paired comparison of the two distinct 75-row runs."""
import csv
from collections import Counter
from pathlib import Path
from statistics import median

from benchmarks.report import MODES, audit

ROOT = Path(__file__).parent
KEY = ("block", "scene", "mode", "model", "speech_ms", "revisions")


def read(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def check_pairs(first, second):
    audit(first)
    audit(second)
    expected = 0
    for line, (old, new) in enumerate(zip(first, second, strict=True), 1):
        if any(old[k] != new[k] for k in KEY):
            raise ValueError(f"Mismatched input at trial {line}")
        # asyncio timers may fire up to one Windows timer tick early.
        if int(new["pause_before_ms"]) < expected - 20:
            raise ValueError(f"Short pause before trial {line}")
        calls = new["provider"].split("|")
        expected = max(5000 * int(new["attempts"]), 30000 if "429" in calls else 0)


def compare(first, second):
    check_pairs(first, second)
    print("Verified 75 pairs. Total paced wait (s):",
          sum(int(r["pause_before_ms"]) for r in second) / 1000)
    for label, rows in (("Original", first), ("Paced", second)):
        print(label, dict(Counter(r["outcome"] for r in rows)))
        providers = Counter(p for r in rows for p in r["provider"].split("|") if p)
        print("Requests:", dict(providers), "Trials with 429:",
              sum("429" in r["provider"].split("|") for r in rows))
    for mode in MODES:
        delta = []
        gained = lost = 0
        for old, new in zip(first, second):
            if old["mode"] != mode or old["scene"] == "moved":
                continue
            a, b = (r["outcome"] == "correct" for r in (old, new))
            gained += b and not a
            lost += a and not b
            if a and b:
                delta.append(int(old["dispatch_ms"]) - int(new["dispatch_ms"]))
        print(mode, "new successes", gained, "new failures", lost,
              "matched correct", len(delta), "median ms saved", median(delta) if delta else None)


if __name__ == "__main__":
    compare(read(ROOT / "trials.csv"), read(ROOT / "trials-paced.csv"))
