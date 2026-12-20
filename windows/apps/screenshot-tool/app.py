"""Screenshot Tool — capture the screen, a window or a region and save it with the date and time in its name."""
import os
import time
from datetime import datetime

import core
from smallapps_win.spec import Input, fail


def _pictures_folder() -> str:
    """The user's Pictures folder (also when OneDrive keeps it), else the home folder."""
    home = os.path.expanduser("~")
    for d in (os.path.join(home, "Pictures"), os.path.join(home, "OneDrive", "Pictures")):
        if os.path.isdir(d):
            return d
    return home


def _user32():
    if os.name != "nt":
        fail("Screenshot Tool reads the Windows screen; it works on Windows only.")
    import ctypes
    from ctypes import wintypes

    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    u.IsWindowVisible.argtypes = [wintypes.HWND]
    u.IsIconic.argtypes = [wintypes.HWND]
    u.GetSystemMetrics.argtypes = [ctypes.c_int]
    try:  # this worker thread sees real pixels on every screen, the same as Pillow's grab
        u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2 (Windows 10 1703+)
    except (AttributeError, OSError):
        pass
    return u


def _screens(u):
    main = (0, 0, u.GetSystemMetrics(0), u.GetSystemMetrics(1))                 # SM_CXSCREEN, SM_CYSCREEN
    allb = (u.GetSystemMetrics(76), u.GetSystemMetrics(77), u.GetSystemMetrics(78), u.GetSystemMetrics(79))
    return {"main": main, "all": allb}


def _own_windows(u):
    """Visible top-level windows of this app (to tuck away while capturing)."""
    import ctypes
    from ctypes import wintypes

    found = []
    pid = os.getpid()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        owner = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd):
            found.append(hwnd)
        return True

    u.EnumWindows(each, 0)
    return found


def _window_box(u):
    import ctypes
    from ctypes import wintypes

    hwnd = u.GetForegroundWindow()
    if not hwnd:
        return None
    owner = wintypes.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
    if owner.value == os.getpid():
        fail("The window in front was Screenshot Tool itself. Press Capture, then click the window you want "
             "before the delay ends (or tick 'Hide this window while capturing').")
    r = wintypes.RECT()
    try:  # the visible frame, without the invisible resize border Windows 10/11 add around windows
        dwm = ctypes.windll.dwmapi.DwmGetWindowAttribute
        dwm.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        ok = dwm(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) == 0
    except (AttributeError, OSError):
        ok = False
    if not ok and not u.GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def _mouse(u):
    import ctypes
    from ctypes import wintypes

    pt = wintypes.POINT()
    u.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def _beep():
    try:
        import winsound
        winsound.MessageBeep(winsound.MB_OK)
    except (ImportError, RuntimeError):
        pass


def _copy_dib(data: bytes) -> bool:
    """Put the picture on the clipboard as CF_DIB (Paint, Word, chat apps paste it)."""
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
    for _ in range(10):  # another program may hold the clipboard for a moment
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
        if not u.SetClipboardData(8, h):     # CF_DIB; on success Windows owns the memory
            k.GlobalFree(h)
            return False
        return True
    finally:
        u.CloseClipboard()


def compute(v: dict):
    p = core.plan(v)                      # check everything before waiting or capturing
    u = _user32()
    from PIL import ImageGrab

    hidden = _own_windows(u) if v.get("hide") else []
    for h in hidden:
        u.ShowWindow(h, 6)                # SW_MINIMIZE: the next window comes to the front
    try:
        if hidden:
            time.sleep(0.5)               # let the minimise animation finish
        points = None
        if p["mode"] == core.POINTS:
            time.sleep(p["delay"])
            _beep()
            first = _mouse(u)
            time.sleep(p["delay"])
            _beep()
            points = (first, _mouse(u))
        else:
            time.sleep(p["delay"])
        window = _window_box(u) if p["mode"] == core.WINDOW else None
        box = core.target(p, _screens(u), window, points)
        when = datetime.now()
        img = ImageGrab.grab(bbox=core.bbox(box), all_screens=True)
    finally:
        for h in hidden:
            u.ShowWindow(h, 9)            # SW_RESTORE
    path, res = core.save(img, p, box, when)
    if p["clipboard"]:
        res.items.append(("Clipboard", "copied, ready to paste" if _copy_dib(core.dib_bytes(img))
                          else "could not copy (another program was using the clipboard)"))
    res.note = ("Protected video (some streaming apps) may show as black: Windows hides it from every screenshot "
                "program.")
    return res


SPEC = {
    "slug": "screenshot-tool",
    "name": "Screenshot Tool",
    "tagline": "Capture region and save with timestamp",
    "button": "Capture",
    "inputs": [
        Input("mode", "What to capture", "select", value=core.MAIN, options=core.MODES,
              help="'Between two mouse points': point at one corner, wait for a beep, move to the opposite "
                   "corner, wait for the second beep"),
        Input("region", "Region: left, top, width, height", value="0, 0, 1280, 720",
              help="For 'Region' only, in screen pixels; e.g. 100, 200, 800, 600 or 800x600+100+200"),
        Input("delay", "Delay (seconds)", "number", value="3",
              help="0 to 60. Time to open a menu or click the window you want"),
        Input("folder", "Save in folder", "folder", value=_pictures_folder()),
        Input("prefix", "File name start", value="Screenshot",
              help="Files are named like 'Screenshot 2026-12-17 22-05-09.png'; an existing file is never replaced"),
        Input("format", "Format", "select", value=next(iter(core.FORMATS)), options=list(core.FORMATS)),
        Input("hide", "Hide this window while capturing", "check", value=True),
        Input("clipboard", "Also copy the picture to the clipboard", "check", value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
