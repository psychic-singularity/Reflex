"""Foreground UI Automation lookup. Keep COM objects on one worker thread."""
import asyncio
import ctypes
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes
from dataclasses import dataclass
import re
import unicodedata

import comtypes
from comtypes.client import CreateObject, GetModule


@dataclass(frozen=True)
class Target:
    identity: tuple
    bounds: tuple

    @property
    def center(self):
        left, top, right, bottom = self.bounds
        return (left + right) // 2, (top + bottom) // 2


def names(text):
    label = re.sub(r"^(click|tap|select)\s+(?:on\s+)?(?:the\s+)?", "",
                   text.strip(), flags=re.I).rstrip(".!?")
    # Spoken digits and their numeral forms share a Unicode character name.
    if len(label) == 1 and label in "0123456789":
        return label, unicodedata.name(label).removeprefix("DIGIT ").lower()
    if label.isascii() and label.isalpha():
        try:
            return label, unicodedata.lookup("DIGIT " + label.upper())
        except KeyError:
            pass
    return (label,)


class Accessibility:
    """Return a Target for one match, False to reject, or None to try vision."""

    def __init__(self):
        self.worker = ThreadPoolExecutor(max_workers=1, initializer=comtypes.CoInitialize)
        self.client = None

    def _connect(self):
        if self.client is None:
            u = GetModule("UIAutomationCore.dll")
            self.client = CreateObject(u.CUIAutomation, interface=u.IUIAutomation)
            self.u = u
            self.roles = {u.UIA_ButtonControlTypeId, u.UIA_HyperlinkControlTypeId,
                          u.UIA_EditControlTypeId, u.UIA_CheckBoxControlTypeId,
                          u.UIA_RadioButtonControlTypeId, u.UIA_MenuItemControlTypeId,
                          u.UIA_TabItemControlTypeId, u.UIA_ListItemControlTypeId,
                          u.UIA_ComboBoxControlTypeId}

    async def focus_window(self, hwnd, current):
        def focus():
            self._connect()
            window = self.client.ElementFromHandle(hwnd)
            if current():
                window.SetFocus()

        try:
            work = asyncio.get_running_loop().run_in_executor(self.worker, focus)
            await asyncio.wait_for(work, timeout=.6)
        except Exception:
            # Activation is verified independently by the foreground handle.
            return

    def _find(self, window, text, size):
        self._connect()
        api, u = self.client, self.u
        root = api.ElementFromHandle(window)
        conditions = [api.CreatePropertyConditionEx(u.UIA_NamePropertyId, name,
                      u.PropertyConditionFlags_IgnoreCase) for name in names(text) if name]
        if not conditions:
            return False
        query = conditions[0] if len(conditions) == 1 else api.CreateOrCondition(*conditions)
        matches = root.FindAll(u.TreeScope_Descendants, query)
        targets = []
        for i in range(matches.Length):
            item = matches.GetElement(i)
            if item.CurrentControlType not in self.roles or item.CurrentIsOffscreen:
                continue
            if not item.CurrentIsEnabled or item.CurrentIsPassword:
                return False  # Explicit rejection. None alone allows a vision fallback.
            rect = item.CurrentBoundingRectangle
            bounds = rect.left, rect.top, rect.right, rect.bottom
            target = Target(tuple(item.GetRuntimeId()), bounds)
            x, y = target.center
            if (rect.right <= rect.left or rect.bottom <= rect.top or
                    not (0 <= x < size[0] and 0 <= y < size[1])):
                return False
            targets.append(target)
            if len(targets) > 1:
                return False
        return targets[0] if targets else None

    async def find(self, window, text, size):
        work = asyncio.get_running_loop().run_in_executor(self.worker, self._find,
                                                         window, text, size)
        try:
            return await asyncio.wait_for(work, timeout=0.25)
        except TimeoutError:
            return None
        except Exception as exc:
            print("Accessibility unavailable", type(exc).__name__, flush=True)
            return None


def belongs_to(window, x, y):
    user = ctypes.windll.user32
    user.WindowFromPoint.argtypes = [wintypes.POINT]
    user.WindowFromPoint.restype = wintypes.HWND
    user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user.GetAncestor.restype = wintypes.HWND
    hwnd = user.WindowFromPoint(wintypes.POINT(x, y))
    return bool(hwnd) and user.GetAncestor(hwnd, 2) == window  # GA_ROOT
