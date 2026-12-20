"""App Usage Tracker — time spent per application: records which program is in front while its window is open,
writes it to a CSV log you choose, and sums it up by app and by day."""
import os

import core
from smallapps_win.spec import Input, Result


def _api():
    import ctypes
    from ctypes import wintypes

    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                             ctypes.POINTER(wintypes.DWORD)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.GetTickCount.restype = wintypes.DWORD
    return ctypes, wintypes, u, k


def probe():
    """The program whose window is in front, and that window's title (Windows only; None elsewhere)."""
    if os.name != "nt":
        return None
    ctypes, wintypes, u, k = _api()
    hwnd = u.GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    n = u.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(hwnd, buf, n + 1)
    name = ""
    h = k.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION: read-only
    if h:
        try:
            size = wintypes.DWORD(1024)
            path = ctypes.create_unicode_buffer(1024)
            if k.QueryFullProcessImageNameW(h, 0, path, ctypes.byref(size)):
                name = os.path.basename(path.value)
        finally:
            k.CloseHandle(h)
    return core.Sample(name or f"process {pid.value}", buf.value)


def idle_seconds() -> float:
    """Seconds since the last key press or mouse move (Windows only; 0 elsewhere)."""
    if os.name != "nt":
        return 0.0
    ctypes, wintypes, u, k = _api()

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    info = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
    if not u.GetLastInputInfo(ctypes.byref(info)):
        return 0.0
    return ((k.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000.0


def make_view(values: dict):
    return core.make_view(values, probe, idle_seconds, available=os.name == "nt")


def compute(v: dict) -> Result:
    return core.summary(v)


SPEC = {
    "slug": "app-usage-tracker",
    "name": "App Usage Tracker",
    "tagline": "Time spent per application",
    "button": "Summarise log",
    "inputs": [
        Input("log", "Usage log (.csv)", "file", "", filetypes=[("CSV log", "*.csv")], new_ok=True,
              help="Where the recording window writes; type a new name to start a new log. Nothing is sent anywhere"),
        Input("group", "Show", "select", core.GROUPS[0], core.GROUPS),
        Input("from", "From date", "text", "", help="e.g. 2026-12-01. Empty = from the start of the log"),
        Input("to", "To date", "text", "", help="Empty = to the end of the log"),
        Input("poll", "Recording: check every (seconds)", "number", "5"),
        Input("idle", "Recording: count as away after (minutes without keyboard or mouse)", "number", "5",
              help="0 = never count as away"),
        Input("titles", "Recording: also write window titles (may include file names or e-mail subjects)", "check",
              False),
    ],
    "compute": compute,
    "live": make_view,
    "live_button": "Open the recording window",
    "form_button": "Settings / summary…",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
