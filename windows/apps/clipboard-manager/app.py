"""Clipboard Manager — history of copied text: keeps the text you copy while its window is open (never images or
files, never text that looks secret), lets you search it and copy a clip back, and can save the clips to a CSV."""
import os
import time

import core
from smallapps_win.spec import Input, Result

CF_UNICODETEXT, GMEM_MOVEABLE = 13, 0x0002


def _api():
    import ctypes
    from ctypes import wintypes

    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetClipboardSequenceNumber.restype = wintypes.DWORD
    u.OpenClipboard.argtypes = [wintypes.HWND]
    u.GetClipboardData.restype = wintypes.HANDLE
    u.GetClipboardData.argtypes = [wintypes.UINT]
    u.SetClipboardData.restype = wintypes.HANDLE
    u.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    u.RegisterClipboardFormatW.restype = wintypes.UINT
    u.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    k.GlobalAlloc.restype = wintypes.HGLOBAL
    k.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k.GlobalFree.argtypes = [wintypes.HGLOBAL]
    k.GlobalSize.restype = ctypes.c_size_t
    k.GlobalSize.argtypes = [wintypes.HGLOBAL]
    return ctypes, u, k


def _open(u) -> bool:
    for _ in range(10):        # another program may hold the clipboard for a moment
        if u.OpenClipboard(None):
            return True
        time.sleep(0.03)
    return False


def sequence() -> int:
    ctypes, u, k = _api()
    return int(u.GetClipboardSequenceNumber())


def read():
    """(text or None, private). private is True when the copying program asked clipboard tools to skip it."""
    ctypes, u, k = _api()
    exclude = u.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing")
    history = u.RegisterClipboardFormatW("CanIncludeInClipboardHistory")
    if exclude and u.IsClipboardFormatAvailable(exclude):
        return None, True
    if not u.IsClipboardFormatAvailable(CF_UNICODETEXT):
        return None, False             # a picture, files or nothing: not kept
    if not _open(u):
        raise OSError("another program is holding the clipboard")
    try:
        if history and u.IsClipboardFormatAvailable(history):
            h = u.GetClipboardData(history)
            p = k.GlobalLock(h) if h else None
            if p:
                try:
                    if k.GlobalSize(h) >= 4 and ctypes.c_uint32.from_address(p).value == 0:
                        return None, True
                finally:
                    k.GlobalUnlock(h)
        h = u.GetClipboardData(CF_UNICODETEXT)
        p = k.GlobalLock(h) if h else None
        if not p:
            return None, False
        try:
            size = k.GlobalSize(h) // 2           # never read past the clipboard's own memory
            text = ctypes.wstring_at(p, size)
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()
    return text.split("\x00", 1)[0], False


def write(text: str) -> bool:
    ctypes, u, k = _api()
    data = text.encode("utf-16-le") + b"\x00\x00"
    if not _open(u):
        return False
    try:
        if not u.EmptyClipboard():
            return False
        h = k.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not h:
            return False
        p = k.GlobalLock(h)
        if not p:
            k.GlobalFree(h)
            return False
        ctypes.memmove(p, data, len(data))
        k.GlobalUnlock(h)
        if not u.SetClipboardData(CF_UNICODETEXT, h):
            k.GlobalFree(h)                      # still ours when SetClipboardData fails
            return False
        return True
    finally:
        u.CloseClipboard()


def make_view(values: dict):
    win = os.name == "nt"
    return core.make_view(values, sequence if win else None, read if win else None, write if win else None,
                          available=win)


def compute(v: dict) -> Result:
    return core.search(v)


SPEC = {
    "slug": "clipboard-manager",
    "name": "Clipboard Manager",
    "tagline": "History of copied text",
    "button": "Search saved clips",
    "inputs": [
        Input("limit", "Clips to keep in the window", "number", "100", help="5 to 1000; the oldest go first"),
        Input("skip_secrets", "Do not keep text that looks like a password, key, card number, CNIC or code",
              "check", True),
        Input("save", "Save clips to (optional .csv)", "file", "", filetypes=[("CSV file", "*.csv")], new_ok=True,
              help="Each new clip is added as a row; type a new name to start a new file. Empty = kept only while "
                   "the window is open"),
        Input("words", "Search saved clips for", "text", "", help="Clips that contain every word. Empty = all"),
        Input("order", "Order", "select", core.ORDERS[0], core.ORDERS),
        Input("rows", "Clips to list", "number", "200"),
    ],
    "compute": compute,
    "live": make_view,
    "live_button": "Open clipboard history",
    "form_button": "Settings / search saved clips…",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
