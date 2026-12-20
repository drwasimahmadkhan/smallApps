"""Color Picker for Devs — type or pick a colour, get HEX, rgb(), hsl(), ARGB and more, check contrast, copy HEX."""
import os
import time

import core
from smallapps_win.spec import Input, fail, number


def _pick_from_screen(wait: int) -> str:
    if os.name != "nt":
        fail("Picking from the screen works on Windows only; type the colour instead.")
    import ctypes
    from ctypes import wintypes
    from PIL import ImageGrab

    u = ctypes.windll.user32
    try:
        u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2: same pixels as the grab
    except (AttributeError, OSError):
        pass
    time.sleep(wait)
    pt = wintypes.POINT()
    if not u.GetCursorPos(ctypes.byref(pt)):
        fail("Windows did not give the mouse position (the screen may be locked). Try again.")
    px = ImageGrab.grab(bbox=(pt.x, pt.y, pt.x + 1, pt.y + 1), all_screens=True).convert("RGB").getpixel((0, 0))
    return core.hex_of(px)


def _copy(text: str) -> bool:
    """Put text on the Windows clipboard (CF_UNICODETEXT)."""
    import ctypes
    from ctypes import wintypes

    k, u = ctypes.windll.kernel32, ctypes.windll.user32
    k.GlobalAlloc.restype = wintypes.HGLOBAL
    k.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    k.GlobalFree.argtypes = [wintypes.HGLOBAL]
    u.SetClipboardData.restype = wintypes.HANDLE
    u.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u.OpenClipboard.argtypes = [wintypes.HWND]
    data = (text + "\0").encode("utf-16-le")
    for _ in range(10):
        if u.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return False
    try:
        u.EmptyClipboard()
        h = k.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
        if not h:
            return False
        ptr = k.GlobalLock(h)
        ctypes.memmove(ptr, data, len(data))
        k.GlobalUnlock(h)
        if not u.SetClipboardData(13, h):     # CF_UNICODETEXT; on success Windows owns the memory
            k.GlobalFree(h)
            return False
        return True
    finally:
        u.CloseClipboard()


def compute(v: dict):
    if v.get("pick"):
        wait = int(number(v.get("delay") or "0", "Delay (seconds)", integer=True, minimum=0, maximum=30))
        core.report("white", v.get("against"), v.get("copy"))   # check the other boxes before waiting
        colour = _pick_from_screen(wait)
    else:
        colour = v.get("colour")
    res, text = core.report(colour, v.get("against"), v.get("copy"))
    if v.get("pick"):
        res.items.insert(0, ("Picked from screen", colour))
    if os.name == "nt":
        res.items.insert(0, ("Copied", text if _copy(text) else "could not copy (another program was using the clipboard)"))
    else:
        res.items.insert(0, ("To copy", text))
    return res


SPEC = {
    "slug": "color-picker-for-devs",
    "name": "Color Picker for Devs",
    "tagline": "Pick colours and copy HEX",
    "button": "Convert and copy",
    "inputs": [
        Input("colour", "Colour", value="#3554D1",
              help="#3554d1, #abc, rgb(53, 84, 209), hsl(229 61% 51% / 80%), 0xFF3554D1, 53,84,209 or a CSS name"),
        Input("pick", "Pick it from the screen instead", "check", value=False,
              help="Press the button, then rest the mouse pointer on the colour before the delay ends"),
        Input("delay", "Delay for picking (seconds)", "number", value="3"),
        Input("against", "Check text contrast against", value="white",
              help="A background colour, in any of the same forms"),
        Input("copy", "Copy to the clipboard as", "select", value=core.COPY_STYLES[0], options=core.COPY_STYLES),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
