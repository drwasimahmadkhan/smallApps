"""Screen Color Picker — read the colour of any pixel on screen as HEX, RGB, HSL, HSV and CMYK."""
import os
import time
from datetime import datetime

import core
from smallapps_win.spec import Input, fail, number


def _user32():
    if os.name != "nt":
        fail("Screen Color Picker reads the Windows screen; it works on Windows only.")
    import ctypes

    u = ctypes.windll.user32
    try:  # real pixel positions on every screen, the same as Pillow's grab uses
        u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except (AttributeError, OSError):
        pass
    return u


def _mouse(u):
    import ctypes
    from ctypes import wintypes

    pt = wintypes.POINT()
    if not u.GetCursorPos(ctypes.byref(pt)):
        fail("Windows did not give the mouse position (the screen may be locked). Try again.")
    return pt.x, pt.y


def compute(v: dict):
    mode = v.get("mode")
    if mode not in core.MODES:
        fail("Choose what to do.")
    log = core.log_path(v.get("log"))
    if mode == core.HISTORY:
        return core.history(log)
    size = core.area(v.get("area"))
    name = core.label(v.get("name"))
    wait = int(number(v.get("delay") or "0", "Delay (seconds)", integer=True, minimum=0, maximum=30))
    point = core.position(v.get("position")) if mode == core.POSITION else None
    u = _user32()
    from PIL import ImageGrab

    time.sleep(wait)
    if point is None:
        point = _mouse(u)
    screen = (u.GetSystemMetrics(76), u.GetSystemMetrics(77), u.GetSystemMetrics(78), u.GetSystemMetrics(79))
    box = core.patch_box(point, size, screen)
    img = ImageGrab.grab(bbox=box, all_screens=True)
    s = core.sample(img, box[:2], point, size)
    res = core.result(s, point, size)
    if log is not None:
        n = core.add_to_log(log, s["rgb"], point, name, datetime.now())
        res.items.append(("Saved", f"to {log.name} ({n} colour{'s' if n != 1 else ''} in it)"))
    return res


SPEC = {
    "slug": "screen-color-picker",
    "name": "Screen Color Picker",
    "tagline": "Pick any colour on screen",
    "button": "Pick",
    "inputs": [
        Input("mode", "What to do", "select", value=core.POINTER, options=core.MODES),
        Input("delay", "Delay (seconds)", "number", value="3",
              help="0 to 30. Press Pick, then rest the mouse pointer on the colour before the time is up"),
        Input("area", "Read", "select", value=next(iter(core.AREAS)), options=list(core.AREAS),
              help="An average is steadier on photos, gradients and smoothed text edges"),
        Input("position", "Screen position x, y", value="640, 360",
              help="For 'Colour at a screen position'; pixels from the top-left of the main screen"),
        Input("log", "Colour log (optional .csv)", "file", filetypes=[("CSV", "*.csv")], new_ok=True,
              help="Each picked colour is added at the end; type a new name to start a log"),
        Input("name", "Name for this colour (optional)", help="e.g. logo blue; saved in the log"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
