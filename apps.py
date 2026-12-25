"""Resolve spoken application names against the Windows Start menu only."""
import asyncio
import ctypes
import json
import os
import re
import subprocess
from functools import lru_cache


def normalize(text):
    return re.sub(r"[\W_]+", " ", text.casefold()).strip()


def request(text):
    match = re.fullmatch(r"(?:open|launch|start) (.+)", text)
    return ("open", match[1]) if match else None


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
    # Prefer exact names. Allow spacing variants and unique whole-word suffixes.
    short = re.sub(r"^the ", "", label).removesuffix(" app")
    if len(short) < 3:
        return None
    matches = {(row["Name"], row["AppID"]) for row in entries if row["AppID"] and
               (normalize(row["Name"]).replace(" ", "") == short.replace(" ", "")
                or normalize(row["Name"]).endswith(" " + short))}
    return next(iter(matches)) if len(matches) == 1 else None


def window_app_id(handle):
    kernel = ctypes.windll.kernel32
    pid = ctypes.c_ulong()
    ctypes.windll.user32.GetWindowThreadProcessId(ctypes.c_void_p(handle), ctypes.byref(pid))
    kernel.OpenProcess.restype = ctypes.c_void_p
    process = kernel.OpenProcess(0x1000, False, pid.value)
    if not process:
        return None
    try:
        buf = ctypes.create_unicode_buffer(512)
        size = ctypes.c_uint(len(buf))
        if kernel.GetApplicationUserModelId(ctypes.c_void_p(process), ctypes.byref(size), buf) == 0:
            return buf.value
    finally:
        kernel.CloseHandle(ctypes.c_void_p(process))
    return None


def matches_title(title, name):
    # Only match a complete app title or the final segment of a document title.
    title = title.strip()
    suffix = re.split(r"\s+[-–—|]\s+", title)[-1]
    return normalize(name) in (normalize(title), normalize(suffix))


def matches_window(handle, name, appid):
    if not handle:
        return False
    if appid:
        identity = window_app_id(handle)
        if identity:
            return identity.casefold() == appid.casefold()
    buf = ctypes.create_unicode_buffer(512)
    ctypes.windll.user32.GetWindowTextW(handle, buf, len(buf))
    return matches_title(buf.value, name)


def foreground(desktop, handle, name, appid=None):
    return matches_window(handle, name, appid) and desktop.focus() == handle


def find_window(name, appid):
    """First matching visible top-level window, in desktop stacking order."""
    user = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
    def visit(hwnd, _):
        if user.IsWindowVisible(hwnd) and user.GetWindowTextLengthW(hwnd):
            cloaked = ctypes.c_ulong()
            ctypes.windll.dwmapi.DwmGetWindowAttribute(
                ctypes.c_void_p(hwnd), 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            if not cloaked.value and matches_window(hwnd, name, appid):
                found.append(hwnd)
                return False
        return True

    user.EnumWindows(visit, 0)
    return found[0] if found else None


def request_focus(hwnd):
    user = ctypes.windll.user32
    if user.IsIconic(hwnd):
        user.ShowWindowAsync(hwnd, 9)  # SW_RESTORE
    user.SetForegroundWindow(hwnd)


async def activate(desktop, name, appid, current, timeout=6):
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    launched = False
    attempts = 0
    while current() and loop.time() < deadline:
        hwnd = await asyncio.to_thread(find_window, name, appid)
        if not current():
            break
        if not hwnd:
            if not launched:
                os.startfile("shell:AppsFolder\\" + appid)
                launched = True
        elif desktop.focus() != hwnd or ctypes.windll.user32.IsIconic(hwnd):
            if attempts >= 4:
                break
            request_focus(hwnd)
            if desktop.focus() != hwnd:
                await desktop.accessibility.focus_window(hwnd, current)
            attempts += 1
        if hwnd and desktop.focus() == hwnd and not ctypes.windll.user32.IsIconic(hwnd):
            await asyncio.sleep(.12)
            if current() and foreground(desktop, hwnd, name, appid):
                return hwnd
        await asyncio.sleep(.08 if not hwnd else .15)
    return None


async def perform(desktop, action, window, live, current):
    entry = resolve(action[1], await asyncio.to_thread(installed))
    if not entry:
        return "No unique Start menu match"
    name, appid = entry
    if not current() or desktop.focus() != window:
        return "Focus changed"
    if not live:
        return "Preview open"
    target = await activate(desktop, name, appid, current)
    return ("Focused " if target else "Could not focus ") + name
