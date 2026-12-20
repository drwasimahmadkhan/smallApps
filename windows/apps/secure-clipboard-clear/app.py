"""Secure Clipboard Clear — empty the clipboard a set time after something is copied (all, or only secrets)."""
import os
import threading
import time
from datetime import datetime

import core
from smallapps_win.spec import Input, fail

CF_UNICODETEXT, CF_HDROP, CF_DIB = 13, 15, 8
_state = {"running": False, "stop": None, "clearer": None, "only_secrets": False, "error": ""}
_lock = threading.Lock()


def _api():
    if os.name != "nt":
        fail("Secure Clipboard Clear works with the Windows clipboard; it works on Windows only.")
    import ctypes
    from ctypes import wintypes

    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetClipboardSequenceNumber.restype = wintypes.DWORD
    u.OpenClipboard.argtypes = [wintypes.HWND]
    u.GetClipboardData.restype = wintypes.HANDLE
    u.GetClipboardData.argtypes = [wintypes.UINT]
    u.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    return u, k


def _open(u) -> bool:
    for _ in range(10):        # another program may hold the clipboard for a moment
        if u.OpenClipboard(None):
            return True
        time.sleep(0.05)
    return False


def _kind(u, k, only_secrets: bool) -> str:
    """What is on the clipboard now, in a few words ('' = nothing to clear)."""
    import ctypes

    if u.IsClipboardFormatAvailable(CF_UNICODETEXT):
        if not only_secrets:
            return "text"
        if not _open(u):
            return ""
        try:
            h = u.GetClipboardData(CF_UNICODETEXT)
            p = k.GlobalLock(h) if h else None
            if not p:
                return ""
            try:
                text = ctypes.wstring_at(p)
            finally:
                k.GlobalUnlock(h)
        finally:
            u.CloseClipboard()
        return core.secret_kind(text)        # the text itself is dropped here, never kept or shown
    if only_secrets:
        return ""
    if u.IsClipboardFormatAvailable(CF_HDROP):
        return "copied files (the list of names)"
    if u.IsClipboardFormatAvailable(CF_DIB):
        return "a picture"
    return "something" if u.CountClipboardFormats() else ""


def _empty(u) -> bool:
    if not _open(u):
        return False
    try:
        return bool(u.EmptyClipboard())
    finally:
        u.CloseClipboard()


def _history_warning() -> str:
    try:
        import winreg

        vals = {}
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Clipboard") as key:
            for name in ("EnableClipboardHistory", "CloudClipboardAutomaticUpload"):
                try:
                    vals[name] = winreg.QueryValueEx(key, name)[0]
                except OSError:
                    vals[name] = None
    except OSError:
        return ""
    return core.history_warning(core.registry_flag(vals["EnableClipboardHistory"]),
                                core.registry_flag(vals["CloudClipboardAutomaticUpload"]))


def _run(stop, clearer, only_secrets):
    u, k = _api()
    while not stop.wait(0.5):
        try:
            seq = u.GetClipboardSequenceNumber()
            kind = _kind(u, k, only_secrets) if seq != clearer.seq else clearer.kind
            with _lock:
                due = clearer.step(seq, datetime.now(), kind)
            if due and u.GetClipboardSequenceNumber() == seq:   # nothing new was copied meanwhile
                if _empty(u):
                    with _lock:
                        clearer.cleared(u.GetClipboardSequenceNumber(), datetime.now())
                        _state["error"] = ""
                else:
                    with _lock:
                        _state["error"] = "another program held the clipboard; trying again"
        except Exception as e:
            with _lock:
                _state["error"] = str(e)


def _stop() -> bool:
    with _lock:
        stop = _state["stop"]
        _state.update(running=False, stop=None)
    if stop:
        stop.set()
        return True
    return False


def confirm(v: dict):
    action = v.get("action")
    if action == core.WATCH:
        return core.describe(core.timeout(v.get("seconds")), bool(v.get("only_secrets")))
    if action == core.NOW:
        return "Empty the clipboard now? Whatever is copied will be gone."
    return None


def compute(v: dict):
    action = v.get("action")
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    limit = core.timeout(v.get("seconds")) if action == core.WATCH else None
    u, k = _api()
    now = datetime.now()
    warning = _history_warning()
    if action == core.NOW:
        if not _empty(u):
            fail("Another program is holding the clipboard. Try again in a moment.")
        res = core.status(dict(_state), now, warning)
        res.items.insert(0, ("Cleared", now.strftime("%H:%M:%S")))
        return res
    if action == core.STOP:
        was = _stop()
        res = core.status(dict(_state), now, warning)
        res.items.insert(0, ("Stopped", "yes" if was else "it was not watching"))
        return res
    if action == core.STATUS:
        with _lock:
            return core.status(dict(_state), now, warning)
    _stop()
    only = bool(v.get("only_secrets"))
    clearer = core.Clearer(limit)
    clearer.step(u.GetClipboardSequenceNumber(), now, _kind(u, k, only))   # what is there now is timed from now
    stop = threading.Event()
    with _lock:
        _state.update(running=True, stop=stop, clearer=clearer, only_secrets=only, error="")
        st = dict(_state)
    threading.Thread(target=_run, args=(stop, clearer, only), daemon=True).start()
    res = core.status(st, now, warning)
    res.note = (warning + " " if warning else "") + "Keep this window open (you can minimise it); closing it stops " \
                                                    "the watching."
    return res


SPEC = {
    "slug": "secure-clipboard-clear",
    "name": "Secure Clipboard Clear",
    "tagline": "Clear clipboard after a timeout",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.WATCH, options=core.ACTIONS),
        Input("seconds", "Clear after", value="30", help="Seconds, or like 2m or 1:30; 5 seconds to 60 minutes"),
        Input("only_secrets", "Only clear text that looks like a password, key, card number or code", "check",
              value=False, help="Checked in memory only; the copied text is never shown or saved"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
