"""Window-local adapter. Never reads another window or injects global input."""
import asyncio
import ctypes as ct
from ctypes import wintypes as w
import time

from PIL import ImageGrab
from main import user
from accessibility import Accessibility

ptr = ct.c_void_p
user.CreateWindowExW.restype = ptr
user.ChildWindowFromPoint.argtypes = [ptr, w.POINT]
user.ChildWindowFromPoint.restype = ptr
gdi = ct.windll.gdi32
gdi.CreateFontW.restype = ptr
gdi.CreateBitmap.restype = ptr
WS_CHILD = 0x50000000


def window(kind, label, style, box, parent=None):
    hwnd = user.CreateWindowExW(0, kind, label, style, *box, parent, None, None, None)
    if not hwnd:
        raise ct.WinError()
    return hwnd


class Controls:
    def __init__(self):
        self.h = window('STATIC', '', 0x80000000, (0, 0, 720, 320))
        self.header = window('STATIC', 'Reflex   /   Isolated benchmark', WS_CHILD | 1,
                             (5, 20, 710, 55), self.h)
        self.font = gdi.CreateFontW(-40, 0, 0, 0, 600, 0, 0, 0, 1, 0, 0, 4, 0, 'Segoe UI')
        user.SendMessageW(self.header, 48, ptr(self.font), 1)
        self.buttons = {}
        self.images = []
        self.scene = ''
        self.reset('label', 0)
        user.ShowWindow(self.h, 4)

    def reset(self, scene, rep):
        for h in self.buttons:
            user.DestroyWindow(h)
        self.buttons.clear()
        for image in self.images:
            gdi.DeleteObject(ptr(image))
        self.images.clear()
        self.scene = scene
        self.frames = 0
        self.hits = []
        self.moved = False
        self.last = -1
        user.SetWindowTextW(self.header, 'Reflex   /   Isolated benchmark')
        colors = ['red', 'blue', 'green']
        for i in range(3):
            n = (i+rep) % 3
            color = scene == 'color'
            label = colors[n] if color else str(6+n)
            # Push-like auto-check controls let us verify receipt of each click.
            h = window('BUTTON', '' if color else label,
                       WS_CHILD | 0x1003 | (0x80 if color else 0),
                       (30+230*i, 110, 200, 130), self.h)
            self.buttons[h] = label
            if color:
                rgb = [0xd93e42, 0x195ee4, 0x11976c][n]
                data = (ct.c_uint32 * (170*100))(*([rgb] * (170*100)))
                bmp = gdi.CreateBitmap(170, 100, 1, 32, data)
                self.images.append(bmp)
                user.SendMessageW(h, 0xf7, 0, ptr(bmp))
            else:
                user.SendMessageW(h, 48, ptr(self.font), 1)
        user.UpdateWindow(self.h)

    def at(self, x, y):
        return user.ChildWindowFromPoint(self.h, w.POINT(x,y))

    def owns_point(self, hwnd, x, y):
        return hwnd == self.h and self.at(x,y) in self.buttons

    def animate(self):
        if self.scene == 'motion':
            tick = int(time.perf_counter()*10)
            if tick != self.last:
                user.SetWindowTextW(self.header, 'Processing ' + '.'*(tick % 9))
                self.last = tick


    def send(self, action, window):
        if action[0] != 'click' or window != self.h:
            raise RuntimeError('Input limited to fixture clicks')
        h = self.at(*action[1:])
        label = 'miss'
        if h in self.buttons:
            before = user.SendMessageW(h, 0xf0, 0, 0)
            user.SendMessageW(h, 0xf5, 0, 0)  # BM_CLICK
            if user.SendMessageW(h, 0xf0, 0, 0) != before:
                label = self.buttons[h]
        self.hits.append((label, time.perf_counter()))

    def move(self):
        for h in self.buttons:
            user.MoveWindow(h, 0, 255, 50, 45, True)
        self.moved = True

    def close(self):
        user.DestroyWindow(self.h)
        gdi.DeleteObject(ptr(self.font))
        for image in self.images:
            gdi.DeleteObject(ptr(image))

def host(conn):
    controls = Controls()
    conn.send(controls.h)
    msg = w.MSG()
    try:
        while True:
            while user.PeekMessageW(ct.byref(msg), None, 0, 0, 1):
                user.TranslateMessage(ct.byref(msg))
                user.DispatchMessageW(ct.byref(msg))
            controls.animate()
            if not conn.poll():
                user.MsgWaitForMultipleObjectsEx(0, None, 5, 0x4FF, 4)
                continue
            operation, args = conn.recv()
            if operation == 'close':
                break
            getattr(controls, operation)(*args)
            conn.send((controls.hits,controls.buttons))
    finally:
        controls.close()


class Fixture:
    def __init__(self):
        import multiprocessing as mp
        self.conn, child = mp.Pipe()
        self.process = mp.Process(target=host, args=(child,), daemon=True)
        self.process.start()
        self.h = self.conn.recv()
        self.accessibility = Accessibility()

    def command(self, op, *args):
        self.conn.send((op,args))
        self.hits, self.buttons = self.conn.recv()

    def reset(self, scene, rep):
        self.moved = False
        self.frames = 0
        self.command('reset', scene, rep)

    def move(self):
        self.command("move")
        self.moved = True

    def at(self, x, y):
        return user.ChildWindowFromPoint(self.h, w.POINT(x,y))

    def focus(self):
        return self.h if user.IsWindow(self.h) else None

    def owns_point(self, hwnd, x, y):
        child = user.ChildWindowFromPoint(self.h, w.POINT(x,y))
        return hwnd == self.h and child and child != hwnd

    async def capture(self):
        if not self.process.is_alive() or not self.focus():
            raise RuntimeError("Fixture unavailable")
        self.frames += 1
        return ImageGrab.grab(window=self.h).convert("RGB")

    def send(self, action, window):
        self.command('send', action, window)

    def close(self):
        self.conn.send(('close', ()))
        self.process.join(3)


async def smoke():
    d = Fixture()
    try:
        for scene in ['label','color']:
            d.reset(scene,0)
            await asyncio.sleep(.2)
            im = await d.capture()
            im.save('runs/'+scene+'.png')
            for _ in range(2):
                start = time.perf_counter()
                print(im.size, await d.accessibility.find(d.h,'click seven',im.size),time.perf_counter()-start)
            d.send(('click',350,165),d.h)
            print(d.hits)
    finally:
        d.close()


if __name__ == '__main__':
    asyncio.run(smoke())
