"""Window Always on Top — keep any window above the others (a calculator, a video, notes), and unpin it again."""
import os
import time

import core
from smallapps_win.spec import Input, fail, number

HWND_TOPMOST, HWND_NOTOPMOST = -1, -2
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
GWL_EXSTYLE, WS_EX_TOPMOST, WS_EX_TOOLWINDOW = -20, 0x00000008, 0x00000080
_pinned = set()      # windows this app pinned (handles), for "Unpin all"


def _api():
    if os.name != "nt":
        fail("Window Always on Top works with Windows' windows; it works on Windows only.")
    import ctypes
    from ctypes import wintypes

    u = ctypes.windll.user32
    u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                               wintypes.UINT]
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.IsWindow.argtypes = [wintypes.HWND]
    u.IsWindowVisible.argtypes = [wintypes.HWND]
    u.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    return u


def _exe(pid):
    import ctypes
    from ctypes import wintypes

    k = ctypes.windll.kernel32
    k.OpenProcess.restype = wintypes.HANDLE
    h = k.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buf))
        if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value)
        return ""
    finally:
        k.CloseHandle(h)


def _info(u, hwnd):
    import ctypes
    from ctypes import wintypes

    title = ctypes.create_unicode_buffer(512)
    u.GetWindowTextW(hwnd, title, 512)
    cls = ctypes.create_unicode_buffer(256)
    u.GetClassNameW(hwnd, cls, 256)
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    ex = u.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    cloaked = wintypes.DWORD()
    try:  # hidden Store-app frames and windows on other virtual desktops report as "cloaked"
        dwm = ctypes.windll.dwmapi.DwmGetWindowAttribute
        dwm.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        dwm(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
    except (AttributeError, OSError):
        pass
    return {"hwnd": int(hwnd), "title": title.value, "cls": cls.value, "pid": pid.value, "exe": _exe(pid.value),
            "topmost": bool(ex & WS_EX_TOPMOST), "tool": bool(ex & WS_EX_TOOLWINDOW), "cloaked": bool(cloaked.value)}


def _windows(u):
    import ctypes
    from ctypes import wintypes

    raw = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        if u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd):
            raw.append(_info(u, hwnd))
        return True

    u.EnumWindows(each, 0)
    return core.visible_windows(raw, os.getpid())


def _topmost(u, hwnd):
    if not u.IsWindow(hwnd):
        return None
    return bool(u.GetWindowLongPtrW(hwnd, GWL_EXSTYLE) & WS_EX_TOPMOST)


def _set(u, w, pin):
    ok = bool(u.SetWindowPos(w["hwnd"], HWND_TOPMOST if pin else HWND_NOTOPMOST, 0, 0, 0, 0,
                             SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE))
    now = _topmost(u, w["hwnd"])
    if now is not None and now == pin:
        (_pinned.add if pin else _pinned.discard)(w["hwnd"])
    return core.outcome(w, pin, ok, now)


def compute(v: dict):
    action = v.get("action")
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    wait = int(number(v.get("delay") or "0", "Delay (seconds)", integer=True, minimum=0, maximum=30)) \
        if action == core.FRONT else 0
    if action in (core.PIN, core.UNPIN) and not str(v.get("window") or "").strip():
        fail("Type the window's number from the list, or part of its title (e.g. Calculator).")
    u = _api()
    if action == core.LIST:
        return core.table(_windows(u))
    if action == core.UNPIN_ALL:
        done = []
        for w in _windows(u):
            if w["hwnd"] in _pinned:
                done.append((core.short(w["title"]), _set(u, w, False)))
        _pinned.clear()
        return core.table(_windows(u), done or [("Unpinned", "none: this app has not pinned any open window")])
    if action == core.FRONT:
        time.sleep(wait)
        hwnd = u.GetForegroundWindow()
        hit = next((w for w in _windows(u) if w["hwnd"] == int(hwnd or 0)), None)
        if hit is None:
            fail("The window in front was this app itself (or the desktop). Press Go, then click the window to "
                 "pin before the delay ends.")
        pin = True
    else:
        hit = core.find(_windows(u), v.get("window"))
        pin = action == core.PIN
    status = _set(u, hit, pin)
    return core.table(_windows(u), [(core.short(hit["title"]), status), ("Program", hit["exe"] or "?")])


SPEC = {
    "slug": "window-always-on-top",
    "name": "Window Always on Top",
    "tagline": "Pin any window on top",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("window", "Window", help="Its number from the list, part of its title, or the program (notepad)"),
        Input("delay", "Delay (seconds)", "number", value="3",
              help="For 'the window in front': time to click the window you want, 0 to 30"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
