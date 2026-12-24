"""Resolve spoken application names against the Windows Start menu only."""
import asyncio
import ctypes
import json
import os
import re
import subprocess
import unicodedata
from functools import lru_cache



def normalize(text):
    return re.sub(r"[\W_]+", " ", text.casefold()).strip()


def arithmetic(text):
    text = text.lower().replace("×", "*").replace("÷", "/").replace("−", "-")
    for phrase, symbol in (("multiplied by", "*"), ("divided by", "/"),
                           ("times", "*"), ("plus", "+"), ("minus", "-")):
        text = re.sub(r"\b" + phrase + r"\b", symbol, text)
    def digit(match):
        try:
            return unicodedata.lookup("DIGIT " + match.group().upper())
        except KeyError:
            return "?"
    text = re.sub("[a-z]+", digit, text)
    if re.fullmatch(r"\s*[0-9]{1,10}(?:\s*[-+*/]\s*[0-9]{1,10}){1,4}\s*", text):
        return re.sub(r"\s+", "", text)
    return None


def request(text):
    math = re.fullmatch(r"(?:find|calculate|compute|what is|solve) (.+?) (?:using|in|with) (.+)", text)
    if math:
        expression = arithmetic(math[1])
        if not expression:
            return ("skip",)
        return ("calculate", re.sub(r"^(?:a|the) ", "", math[2]), expression)
    app = re.fullmatch(r"(open|launch|start|close|quit) (.+)", text)
    if app:
        return ("close" if app[1] in ("close", "quit") else "open", app[2])
    return None


@lru_cache(maxsize=1)
def installed():
    script = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
              "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress")
    raw = subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive",
                                   "-Command", script], encoding="utf-8", timeout=10,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
    return json.loads(raw.lstrip("\ufeff"))


def resolve(label, entries):
    label = normalize(label)
    candidates = {label, re.sub(r"^the ", "", label).removesuffix(" app")}
    for key in sorted(candidates, key=len, reverse=True):
        matches = {(row["Name"], row["AppID"]) for row in entries
                   if key and normalize(row["Name"]) == key and row["AppID"]}
        if len(matches) == 1:
            return next(iter(matches))
        if matches:
            break
    return None


def foreground(desktop, handle, name):
    buf = ctypes.create_unicode_buffer(512)
    ctypes.windll.user32.GetWindowTextW(handle, buf, len(buf))
    return desktop.focus() == handle and normalize(buf.value) == normalize(name)


async def perform(desktop, action, window, live, current):
    entry = resolve(action[1], await asyncio.to_thread(installed))
    if not entry:
        return "No unique Start menu match"
    name, appid = entry
    if not current() or desktop.focus() != window:
        return "Focus changed"
    if action[0] == "close":
        if not foreground(desktop, window, name):
            return "Focus the named app first"
        if not live:
            return "Preview close"
        if not ctypes.windll.user32.PostMessageW(window, 0x0010, 0, 0):
            return "Close request failed"
        return "Close requested"
    if not live:
        return "Preview " + action[0]
    if action[0] == "open" or not foreground(desktop, window, name):
        os.startfile("shell:AppsFolder\\" + appid)
    if action[0] == "open":
        return "Launch requested"
    # Wait for the requested app. Never type into the previous foreground window.
    for _ in range(50):
        if not current():
            return "Cancelled"
        target = desktop.focus()
        if target and foreground(desktop, target, name):
            size = (ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1))
            match = await desktop.accessibility.find(target, "click " + action[2][0], size)
            if match and desktop.owns_point(target, *match.center):
                break
        await asyncio.sleep(.08)
    else:
        return "Visible numeric keypad required"
    import pyautogui as gui
    gui.PAUSE = 0
    for key in ["esc", *action[2], "enter"]:
        if not current() or not foreground(desktop, target, name):
            return "Input interrupted"
        if key == "+":
            gui.hotkey("shift", "=")
        elif key == "*":
            gui.hotkey("shift", "8")
        else:
            gui.press(key)
        await asyncio.sleep(.035)
    return "Calculation sent"
