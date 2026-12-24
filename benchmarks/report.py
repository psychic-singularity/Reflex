"""Audit and summarize the public trial log without credentials or Windows."""
import csv
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import median
import sys

MODES = ("sequential", "concurrent", "hybrid")
TARGETS = {"label":"7", "motion":"7", "color":"blue", "correction":"8", "moved":None}


def audit(rows):
    expected = {(str(b),s,m) for b in range(1,6) for s in TARGETS for m in MODES}
    assert len(rows) == 75
    assert {(r["block"],r["scene"],r["mode"]) for r in rows} == expected
    assert len({r["model"] for r in rows}) == 1
    speech = {}
    for r in rows:
        key = (r["block"],r["scene"])
        assert speech.setdefault(key,r["speech_ms"]) == r["speech_ms"]
        assert bool(r["dispatch_ms"]) == bool(r["hit"])
        assert (r["outcome"]=="correct") == (r["hit"]==TARGETS[r["scene"]])
        assert not r["hit"] or r["outcome"] in ("correct","wrong")
        if r["outcome"]=="stale_rejected":
            assert r["scene"]=="moved" and r["candidate"]==r["changed"]=="1" and not r["hit"]
        if r["mode"]!="hybrid":
            assert r["route"]!="uia"
        assert len(list(filter(None,r["provider"].split("|")))) == int(r["attempts"])


def summary(rows):
    audit(rows)
    paired = {}
    for mode in MODES:
        group = [r for r in rows if r["mode"]==mode]
        good = [r for r in group if r["outcome"]=="correct"]
        lat = sorted(int(r["dispatch_ms"]) for r in good)
        paired[mode] = {(r["block"],r["scene"]):int(r["dispatch_ms"]) for r in good}
        print(mode,dict(Counter(r["outcome"] for r in group)))
        if lat:
            print("Median, nearest-rank P95, mean, under 1000 ms:",
                  median(lat),lat[ceil(.95*len(lat))-1],round(sum(lat)/len(lat),1),sum(x<1000 for x in lat))
        print("Attempts, interrupted:", *(sum(int(r[k]) for r in group) for k in ("attempts","cancelled")))
        for scene in TARGETS:
            items = [r for r in group if r["scene"]==scene]
            times = [int(r["dispatch_ms"]) for r in items if r["outcome"]=="correct"]
            print(scene, len(times), median(times) if times else "-", sum(t<1000 for t in times),
                  dict(Counter(r["outcome"] for r in items)))
    for old,new in [("sequential","concurrent"), ("concurrent","hybrid"), ("sequential","hybrid")]:
        a,b = paired[old],paired[new]
        differences = [a[k]-b[k] for k in a.keys() & b.keys()]
        if differences:
            print(old,"to",new,"paired n, median ms saved, faster:",
                  len(differences), median(differences), sum(x>0 for x in differences))


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name("trials.csv")
    with path.open(newline="") as handle:
        summary(list(csv.DictReader(handle)))
