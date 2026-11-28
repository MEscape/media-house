"""Tiny Windows GUI driver (ctypes only): focus Resolve, send keys/mouse, screenshot."""
import ctypes, time, sys
from ctypes import wintypes
from PIL import ImageGrab
user32 = ctypes.windll.user32
try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception: pass

def find_resolve():
    found = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _):
        n = user32.GetWindowTextLengthW(h)
        if n and user32.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(n + 1); user32.GetWindowTextW(h, b, n + 1)
            if b.value.startswith("DaVinci Resolve"): found.append((h, b.value))
        return True
    user32.EnumWindows(cb, 0)
    return found[0] if found else (None, "")

def focus():
    h, title = find_resolve()
    if not h: raise SystemExit("no Resolve window")
    user32.ShowWindow(h, 9); user32.SetForegroundWindow(h); time.sleep(0.4)
    return h, title

def rect(h):
    r = wintypes.RECT(); user32.GetWindowRect(h, ctypes.byref(r)); return r.left, r.top, r.right, r.bottom

def shot(path, h=None):
    h = h or find_resolve()[0]
    l, t, r, b = rect(h)
    ImageGrab.grab(bbox=(l, t, r, b), all_screens=True).save(path)
    return (l, t, r, b)

if __name__ == "__main__":
    h, title = focus(); print(title, rect(h))
    print(shot(sys.argv[1]))
