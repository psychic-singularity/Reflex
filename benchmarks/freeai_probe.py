"""FreeAI image compatibility and grounding probe. No desktop or microphone access."""
import argparse
import asyncio
import csv
import json
from pathlib import Path
from time import perf_counter as now

from dotenv import dotenv_values
import httpx
from PIL import Image, ImageDraw, ImageFont

from brain import PROMPT, encode, point

BASE = "https://www.freeai.com/api/v1"
SUITES = {
    "probe": [("color",2),("label",0),("color",0),("label",1),("color",1),("label",2)],
    "checks": [("correction",1),("missing",0)],
}


def sample(task, index):
    image = Image.new("RGB", (720, 320), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("segoeuib.ttf", 52)
    for i in range(3):
        x = 30 + 230*i
        box = (x,110,x+199,239)
        draw.rounded_rectangle(box, 6, "#f1f3f6", "#c0c5cc")
        j = (i-index+(2 if task == "correction" else 1)) % 3
        if task == "color":
            draw.rectangle((x+15,125,x+184,224), ["#d93e42","#195ee4","#11976c"][j])
        else:
            draw.text((x+100,175),str(6+j),font=font,fill="black",anchor="mm")
    return image, {"color": "Click the blue button", "label": "Click seven",
                   "correction": "Click seven, actually click eight", "missing": "Click nine"}[task]


async def probe(client, model, task, index):
    image, text = sample(task,index)
    content = [{"type":"text","text":PROMPT + text},
               {"type":"image_url","image_url":{"url":"data:image/jpeg;base64," + encode(image)}}]
    payload = {"model":model,"stream":True,"messages":[{"role":"user","content":content}]}
    result = dict(model=model,task=task,position=index,served="",http="",outcome="no_point",
                  x="",y="",ms="")
    start = now()
    try:
        async with asyncio.timeout(12):
            async with client.stream("POST",BASE+"/chat/completions",json=payload) as response:
                result["http"] = response.status_code
                if not response.is_success:
                    result["outcome"] = "rejected"
                    return result
                buffer = ""
                async for line in response.aiter_lines():
                    if not line.startswith("data:") or line.endswith("[DONE]"):
                        continue
                    event = json.loads(line[5:])
                    result["served"] = event.get("model") or result["served"]
                    if "error" in event:
                        result["outcome"] = "stream_error"
                        break
                    for choice in event.get("choices",[]):
                        buffer += choice.get("delta",{}).get("content") or ""
                    try:
                        value = json.loads(buffer)
                    except ValueError:
                        continue
                    if task == "missing" and value == {}:
                        result["outcome"] = "abstained"
                    action = point(value, image.size)
                    if action[0] == "click":
                        _,x,y = action
                        result.update(x=x,y=y,outcome="false_click" if task=="missing" else "hit" if 30+230*index<=x<230+230*index and 110<=y<240 else "miss")
                    return result
    except (httpx.TimeoutException,TimeoutError):
        result["outcome"]="timeout"
    except (httpx.HTTPError, ValueError) as error:
        result["outcome"]=type(error).__name__
    finally:
        result["ms"]=round(1000*(now()-start))
    return result


async def main(suite):
    output = Path(f"runs/freeai-{suite}.csv")
    output.parent.mkdir(exist_ok=True)
    token = dotenv_values(".env")["FREEAI_API_KEY"]
    async with httpx.AsyncClient(headers={"Authorization":"Bearer "+token},timeout=12) as client:
        models = (await client.get(BASE+"/models")).raise_for_status().json()["data"]
        candidates = [m["id"] for m in models if m.get("free") and
                      not m.get("capabilities",{}).get("tool_selection_only")]
        with output.open("x",newline="") as f:
            writer = None
            for task, index in SUITES[suite]:
                next_round = []
                for model in candidates:
                    row = await probe(client,model,task,index)
                    print(row,flush=True)
                    if not writer:
                        writer = csv.DictWriter(f,fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    f.flush()
                    if row["http"] not in (400,403,404,422):
                        next_round.append(model)
                    await asyncio.sleep(1)
                candidates = next_round


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=SUITES, default="probe")
    asyncio.run(main(parser.parse_args().suite))
