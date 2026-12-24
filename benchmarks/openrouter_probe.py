"""Screen pinned free OpenRouter vision endpoints on the same FreeAI fixtures."""
import asyncio
import csv
import json
from pathlib import Path
from time import perf_counter

import httpx
from dotenv import dotenv_values

from benchmarks.freeai_probe import sample, SUITES
from brain import PROMPT, encode, point

BASE = "https://openrouter.ai/api/v1"
OUT = Path("runs/openrouter-screen.csv")


async def discover(client):
    data = (await client.get(BASE + "/models")).raise_for_status().json()["data"]
    for model in data:
        arch = model["architecture"]
        if not (model["id"].endswith(":free") and "image" in arch["input_modalities"]
                and arch["output_modalities"] == ["text"]):
            continue
        url = BASE + "/models/" + model["id"] + "/endpoints"
        endpoints = (await client.get(url)).raise_for_status().json()["data"]["endpoints"]
        for endpoint in endpoints:
            if all(float(endpoint["pricing"].get(k, 0)) == 0
                   for k in ("prompt", "completion", "image", "request")):
                yield model["id"], endpoint["tag"]
                break


async def probe(client, model, tag, task, index):
    image, text = sample(task,index)
    content = [{"type":"text","text":PROMPT + text},
               {"type":"image_url","image_url":{"url":"data:image/jpeg;base64," + encode(image)}}]
    payload = {"model":model, "stream":True, "temperature":0, "max_tokens":256,
               "reasoning":{"enabled":False},
               "provider":{"only":[tag],"allow_fallbacks":False},
               "messages":[{"role":"user","content":content}]}
    row = dict(model=model, pin=tag, served="", provider="", task=task, position=index,
               http="", outcome="no_point", x="", y="", ms="")
    start = perf_counter()
    try:
        async with asyncio.timeout(12):
            async with client.stream("POST", BASE+"/chat/completions", json=payload) as response:
                row["http"] = response.status_code
                if not response.is_success:
                    row["outcome"] = "http_error"
                    await response.aread()
                    return row
                buffer = ""
                async for line in response.aiter_lines():
                    if not line.startswith("data:") or line.endswith("[DONE]"):
                        continue
                    event = json.loads(line[5:])
                    for key, field in [("model","served"),("provider","provider")]:
                        row[field] = event.get(key) or row[field]
                    if "error" in event:
                        row["outcome"] = "stream_error"
                        break
                    for choice in event.get("choices",[]):
                        buffer += choice.get("delta",{}).get("content") or ""
                    try:
                        value = json.loads(buffer)
                    except ValueError:
                        continue
                    if task == "missing" and value == {}:
                        row["outcome"] = "abstained"
                    action = point(value, image.size)
                    if action[0] == "click":
                        _, x, y = action
                        hit = 30+230*index <= x < 230+230*index and 110 <= y < 240
                        outcome = "false_click" if task=="missing" else ("hit" if hit else "miss")
                        row.update(x=x, y=y, outcome=outcome)
                    return row
    except (httpx.TimeoutException, TimeoutError):
        row["outcome"] = "timeout"
    except (httpx.HTTPError, ValueError) as error:
        row["outcome"] = type(error).__name__
    finally:
        row["ms"] = round(1000*(perf_counter()-start))
    return row


async def run():
    token = dotenv_values(".env")["OPENROUTER_API_KEY"]
    OUT.parent.mkdir(exist_ok=True)
    async with httpx.AsyncClient(headers={"Authorization":"Bearer "+token},timeout=12) as client:
        choices = [entry async for entry in discover(client)]
        print(choices,flush=True)
        with OUT.open("x",newline="") as f:
            writer = None
            for task,index in SUITES["probe"] + SUITES["checks"]:
                for model,tag in choices:
                    start = perf_counter()
                    row = await probe(client,model,tag,task,index)
                    if writer is None:
                        writer = csv.DictWriter(f,fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    f.flush()
                    print(row,flush=True)
                    if row["http"] in (401,402):
                        return
                    await asyncio.sleep(max(.25, 3.3 - (perf_counter()-start)))


if __name__ == "__main__":
    asyncio.run(run())
