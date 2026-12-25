"""Foreground UI Automation lookup. Keep COM objects on one worker thread."""
import asyncio
import ctypes
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes
from dataclasses import dataclass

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


class Accessibility:
    """Keep native objects on one worker and return only plain values."""

    def __init__(self):
        self.worker = ThreadPoolExecutor(max_workers=1, initializer=comtypes.CoInitialize)
        self.client = None
        self.pending = None
        self.worker.submit(self._connect)  # Initialize COM while the listener starts.

    def _connect(self):
        if self.client is not None:
            return
        u = GetModule("UIAutomationCore.dll")
        api = CreateObject(u.CUIAutomation, interface=u.IUIAutomation)
        roles = {u.UIA_ButtonControlTypeId, u.UIA_HyperlinkControlTypeId,
                 u.UIA_EditControlTypeId, u.UIA_CheckBoxControlTypeId,
                 u.UIA_RadioButtonControlTypeId, u.UIA_MenuItemControlTypeId,
                 u.UIA_TabItemControlTypeId, u.UIA_ListItemControlTypeId,
                 u.UIA_ComboBoxControlTypeId}
        cache = api.CreateCacheRequest()
        for prop in ("Name", "BoundingRectangle", "RuntimeId"):
            cache.AddProperty(getattr(u, "UIA_" + prop + "PropertyId"))
        condition = None
        for role in roles:
            match = api.CreatePropertyCondition(u.UIA_ControlTypePropertyId, role)
            condition = match if condition is None else api.CreateOrCondition(condition, match)
        for prop, value in (("IsOffscreen", False), ("IsPassword", False), ("IsEnabled", True)):
            match = api.CreatePropertyCondition(getattr(u, "UIA_" + prop + "PropertyId"), value)
            condition = api.CreateAndCondition(condition, match)
        # Reuse the query on this worker. Each scan still reads fresh controls.
        self.condition, self.cache = condition, cache
        self.u, self.client = u, api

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

    async def focused_id(self):
        def read():
            self._connect()
            item = self.client.GetFocusedElement()
            if item and not item.CurrentIsPassword and item.CurrentIsEnabled:
                return tuple(item.GetRuntimeId()) or None
        try:
            work = asyncio.get_running_loop().run_in_executor(self.worker, read)
            return await asyncio.wait_for(work, .15)
        except Exception:
            return None

    def _controls(self, window, size):
        self._connect()
        api, u = self.client, self.u
        items = api.ElementFromHandle(window).FindAllBuildCache(u.TreeScope_Descendants, self.condition, self.cache)
        if items.Length > 100:
            return []
        result = []
        for index in range(items.Length):
            item = items.GetElement(index)
            name = (item.CachedName or "").strip()
            rect = item.CachedBoundingRectangle
            if not name or len(name) > 100 or rect.right <= rect.left or rect.bottom <= rect.top:
                continue
            identity = tuple(item.GetCachedPropertyValue(u.UIA_RuntimeIdPropertyId))
            target = Target(identity, (rect.left, rect.top, rect.right, rect.bottom))
            x, y = target.center
            if identity and 0 <= x < size[0] and 0 <= y < size[1]:
                result.append((name, target))
        return result

    async def controls(self, window, size):
        # A timed-out COM call can still be running. Do not queue stale scans.
        if self.pending is not None and not self.pending.done():
            return []
        self.pending = self.worker.submit(self._controls, window, size)
        try:
            return await asyncio.wait_for(asyncio.wrap_future(self.pending), .25)
        except TimeoutError:
            return []
        except Exception as error:
            print("Control map unavailable", type(error).__name__, flush=True)
            return []


def belongs_to(window, x, y):
    user = ctypes.windll.user32
    user.WindowFromPoint.argtypes = [wintypes.POINT]
    user.WindowFromPoint.restype = wintypes.HWND
    user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user.GetAncestor.restype = wintypes.HWND
    hwnd = user.WindowFromPoint(wintypes.POINT(x, y))
    return bool(hwnd) and user.GetAncestor(hwnd, 2) == window  # GA_ROOT
