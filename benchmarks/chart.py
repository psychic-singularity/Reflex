"""Render an offline dot plot. Failures are counts, never zero-latency dots."""
from pathlib import Path
import argparse
import csv
from statistics import median
from report import audit, MODES

ROOT = Path(__file__).parent
parser = argparse.ArgumentParser()
parser.add_argument("--paced", action="store_true")
paced = parser.parse_args().paced
suffix = "-paced" if paced else ""
with (ROOT / f"trials{suffix}.csv").open(newline="") as f:
    rows = list(csv.DictReader(f))
audit(rows)
out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="475" viewBox="0 0 1000 475">',
       '<title>Time to verified correct clicks in 60 actionable trials</title>',
       '<rect width="1000" height="475" rx="16" fill="#f6f8fa"/>',
       '<g font-family="Segoe UI, sans-serif" fill="#162a40">']


def label(x,y,txt,size=15,bold=False,color="#162a40"):
    weight = 650 if bold else 400
    out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}">{txt}</text>')


def line(x,y,x2,y2,color,width=1):
    out.append(f'<path d="M{x},{y} L{x2},{y2}" stroke="{color}" stroke-width="{width}"/>')


label(34,43,"Paced run · Time from speech end to verified click" if paced else
      "Time from speech end to verified click",27,True)
label(34,71,"Each dot is one correct click. Vertical marks show medians. 20 actionable trials per mode.",16)
scale = max(4000, max(int(r["dispatch_ms"] or 0) for r in rows))
scale = ((scale+999)//1000)*1000
def position(ms):
    return 175+ms*550/scale
for ms in range(0,scale+1,1000):
    x = position(ms)
    line(x,123,x,371,"#be5354" if ms==1000 else "#d8e0e7",2 if ms==1000 else 1)
    label(x-8,398,f"{ms//1000} s",14)
label(position(1000)-25,111,"Target",14,True,"#a23a38")
label(764,111,"Median",14,True)
label(894,111,"Correct",14,True)
for i,mode in enumerate(MODES):
    color = ["#475c75","#345bb9","#07836c"][i]
    lat = sorted(int(r["dispatch_ms"]) for r in rows if r["mode"]==mode and r["outcome"]=="correct")
    y = 162+i*84
    label(34,y+6,mode.capitalize(),17,True,color)
    line(175,y,725,y,"#d8e0e7")
    stack = []
    for ms in lat:
        x = position(ms)
        for dy in [0,-10,10,-20,20,-30,30]:
            if all(abs(x-a)>=10 or dy!=b for a,b in stack):
                break
        stack.append((x,dy))
        out.append(f'<circle cx="{x}" cy="{y+dy}" r="5" fill="{color}"><title>{ms} ms</title></circle>')
    if lat:
        x = position(median(lat))
        line(x,y-33,x,y+33,"#132c45",2)
        label(764,y+6,f"{median(lat):,.0f} ms",17,True)
    label(894,y+6,f"{len(lat)} / 20",17,True)
label(34,447,"Timed speech replay  /  Windows test controls  /  15 moved-target trials scored separately",15)
out.append("</g></svg>")
(ROOT/f"latency{suffix}.svg").write_text("\n".join(out),encoding="utf-8")
