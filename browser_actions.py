"""Browser intents and verified Windows browser dispatch."""
import asyncio
import ctypes
import json
from functools import lru_cache
import os
import re
import winreg

import apps


def browser_request(text):
    """Build (browser, optional app, optional search) from common speech."""
    text = text.lower().strip().rstrip(".!?")
    text = re.sub(r"^in (.+?)[, ]+((?:search|look up|open a new tab)\b.*)", r"open \1 and \2", text)
    tab = r"(?:(?:open|create|start|make)(?: up)? )?(?:(?:a|another|the) )?new tab"
    search = r"(?:search(?: the web)?(?: for)?|look up|find information (?:on|about)) "
    join = r",? (?:and(?: then)?|then) "
    app = ""
    prefix = re.fullmatch(r"(?:open(?: up)?|launch|start|switch to) (.+?)" + join + r"(.+)", text)
    if prefix and not re.fullmatch(tab, "open " + prefix[1]):
        app, text = prefix.groups()
    if re.fullmatch(tab, text):
        return ("browser", app, "")
    named = re.fullmatch(tab + r" (?:in|on|using) (.+)", text)
    if named:
        return ("browser", named[1], "")
    text = re.sub("^" + tab + join, "", text)
    query = re.fullmatch(search + r"(.+)", text)
    if not query:
        return None
    value = query[1].strip()
    if not app:
        for separator in (" using ", " in ", " on "):
            before, sep, after = value.rpartition(separator)
            if sep and browser_path(after):
                value, app = before, after
                break
    return ("browser", app, value)


@lru_cache(maxsize=1)
def browsers():
    """Use registered StartMenuInternet clients, never spoken executable paths."""
    rows = []
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, r"SOFTWARE\Clients\StartMenuInternet") as root:
                for i in range(winreg.QueryInfoKey(root)[0]):
                    try:
                        with winreg.OpenKey(root, winreg.EnumKey(root, i)) as item:
                            name = winreg.QueryValue(item, None)
                            cmd = winreg.QueryValue(item, r"shell\open\command")
                            path = os.path.expandvars(cmd.split('"')[1] if cmd.startswith('"')
                                                       else cmd[:cmd.lower().index(".exe")+4])
                            if os.path.isfile(path):
                                rows.append({"Name": name, "AppID": os.path.normcase(path)})
                    except (OSError, ValueError, IndexError):
                        continue
        except OSError:
            continue
    return rows


def browser_path(name):
    match = apps.resolve(name, browsers())
    return match[1] if match else None


def executable(hwnd):
    pid = ctypes.c_ulong()
    ctypes.windll.user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x1000, False, pid.value)
    if not handle:
        return None
    try:
        buf = ctypes.create_unicode_buffer(32768)
        length = ctypes.c_ulong(len(buf))
        if kernel.QueryFullProcessImageNameW(ctypes.c_void_p(handle), 0, buf, ctypes.byref(length)):
            return os.path.normcase(buf.value)
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


async def perform(desktop, action, window, live, current):
    _, name, query = action
    if query and (len(query) > 180 or not query.isascii() or not query.isprintable()):
        return "Search needs short printable text"
    path = browser_path(name) if name else executable(window)
    if not path or not any(row["AppID"] == path for row in browsers()):
        return "Focus or name a registered browser"
    if not live:
        return "Preview search" if query else "Preview new tab"
    if name and executable(window) != path:
        entry = apps.resolve(name, await asyncio.to_thread(apps.installed))
        if not entry or not current() or desktop.focus() != window:
            return "Browser unavailable or focus changed"
        window = await apps.activate(desktop, *entry, current)
    if not window or executable(window) != path:
        return "Could not focus browser"

    import pyautogui as gui
    gui.PAUSE = 0

    def allowed():
        return current() and desktop.focus() == window and not ctypes.windll.user32.GetAsyncKeyState(0x77)

    if not allowed():
        return "Focus changed"
    gui.hotkey("ctrl", "t")
    if not query:
        return "New tab requested"
    await asyncio.sleep(.22)
    if not allowed():
        return "Search interrupted"
    gui.hotkey("ctrl", "k")
    await asyncio.sleep(.16)
    field = await desktop.accessibility.search_field(window)
    if not field or not allowed():
        return "Browser search field unavailable"
    for character in query:
        if not allowed():
            return "Search interrupted"
        gui.write(character)
        await asyncio.sleep(.005)
    await asyncio.sleep(.12)
    final = await desktop.accessibility.search_field(window)
    if (not final or final[0] != field[0] or final[1].lstrip("? ").casefold() != query.casefold()
            or not allowed()):
        return "Search unverified • Enter withheld"
    gui.press("enter")
    return "Search submitted"


def needs_interpretation(text, action):
    """Avoid sending unrelated speech to the optional text planner."""
    if not action or action[0] not in ("skip", "open"):
        return False
    return bool(re.search(r"\b(search|tab|look up|web|internet|browse)\b", text, re.I)
                and not re.search(r"\b(don't|do not|never|cancel|stop|instead|not)\b", text, re.I))


def validated_plan(data, text):
    """Allow only a new tab or a browser search, using verbatim transcript slots."""
    if not isinstance(data, dict) or set(data) != {"intent", "browser", "query"}:
        return ("skip",)
    if not all(isinstance(v, str) for v in data.values()):
        return ("skip",)
    intent = data["intent"]
    name, query = data["browser"].strip().lower(), data["query"].strip().lower()
    text = text.lower()
    if name and (not browser_path(name) or not re.search(r"\b" + re.escape(name) + r"\b", text)):
        return ("skip",)
    if intent == "tab" and not query and re.search(r"\btab\b", text):
        return ("browser", name, "")
    if intent == "search" and query and query in text and query.isprintable() and len(query) <= 180:
        return ("browser", name, query)
    return ("skip",)


async def interpret(client, model, key, text):
    """Text only. The response cannot contain instructions for the OS."""
    prompt = """Classify one explicit browser command. Output JSON only:
{"intent":"search" or "tab" or "skip","browser":"","query":""}.
Copy the browser name and search terms exactly from the utterance, without command words.
Use an empty browser for the active browser. A search opens a new tab automatically.
Skip conversation, corrections, negation, ambiguous or unrelated tasks and any other action.
Never invent a query or browser. Utterance: """
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    response = await client.post(url, headers={"x-goog-api-key": key}, json={
        "contents": [{"parts": [{"text": prompt + text}]}],
        "generationConfig": {"responseMimeType": "application/json",
                             "thinkingConfig": {"thinkingLevel": "minimal"}}})
    response.raise_for_status()
    result = response.json()["candidates"][0]["content"]["parts"][-1]["text"]
    return validated_plan(json.loads(result), text)
