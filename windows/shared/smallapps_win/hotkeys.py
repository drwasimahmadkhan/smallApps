"""Global hotkeys for smallApps Windows apps: read "Ctrl+Alt+N" style text and listen with RegisterHotKey.

Windows delivers a hotkey registered with RegisterHotKey(NULL, ...) as a WM_HOTKEY message to the thread that
registered it, so that thread must run a message loop. HotkeyListener does both on its own daemon thread and
puts every press in a queue.Queue. tkinter is not thread safe, so the listener never touches a window: the app
takes the presses with poll() from tkinter's own thread (a LiveView's render(), which the live window calls
with after(), or pump() below). Nothing here imports tkinter.

Honest limits: a hotkey works only while the app is running (no service, no start with Windows). A combination
that Windows or another program already owns cannot be registered; start() reports it by name instead of
failing silently. Ctrl+Alt+<key> is AltGr on some European keyboard layouts and can stop that character being
typed there; a hotkey with Win or Shift avoids that.
"""
from __future__ import annotations

import queue
import re
import sys
import threading
from dataclasses import dataclass
from typing import Callable

from .spec import fail

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
WM_HOTKEY, WM_QUIT, WM_USER = 0x0312, 0x0012, 0x0400
ERROR_HOTKEY_ALREADY_REGISTERED = 1409
MAX_HOTKEYS = 40

_MOD_NAMES = {"ctrl": MOD_CONTROL, "control": MOD_CONTROL, "ctl": MOD_CONTROL, "alt": MOD_ALT,
              "shift": MOD_SHIFT, "win": MOD_WIN, "windows": MOD_WIN, "winkey": MOD_WIN}
_MOD_ORDER = ((MOD_WIN, "Win"), (MOD_CONTROL, "Ctrl"), (MOD_ALT, "Alt"), (MOD_SHIFT, "Shift"))  # as Windows writes them


def _keys() -> dict[str, tuple[int, str]]:
    """Key name (lower case) -> (virtual-key code, the name as shown)."""
    k: dict[str, tuple[int, str]] = {}
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        k[c.lower()] = (ord(c), c)
    for d in "0123456789":
        k[d] = (ord(d), d)
        k["num" + d] = k["numpad" + d] = (0x60 + int(d), "Num" + d)
    for n in range(1, 25):
        k[f"f{n}"] = (0x6F + n, f"F{n}")
    for names, vk, shown in ((("space", "spacebar"), 0x20, "Space"), (("enter", "return"), 0x0D, "Enter"),
                             (("home",), 0x24, "Home"), (("end",), 0x23, "End"),
                             (("pageup", "pgup"), 0x21, "PageUp"), (("pagedown", "pgdn"), 0x22, "PageDown"),
                             (("insert", "ins"), 0x2D, "Insert"), (("delete", "del"), 0x2E, "Delete"),
                             (("up",), 0x26, "Up"), (("down",), 0x28, "Down"), (("left",), 0x25, "Left"),
                             (("right",), 0x27, "Right"), (("pause", "break"), 0x13, "Pause"),
                             (("scrolllock",), 0x91, "ScrollLock"),
                             (("numadd", "numplus"), 0x6B, "NumPlus"), (("numsubtract", "numminus"), 0x6D, "NumMinus"),
                             (("nummultiply",), 0x6A, "NumMultiply"), (("numdivide",), 0x6F, "NumDivide")):
        for n in names:
            k[n] = (vk, shown)
    for ch, vk in ((";", 0xBA), ("=", 0xBB), (",", 0xBC), ("-", 0xBD), (".", 0xBE), ("/", 0xBF), ("`", 0xC0),
                   ("[", 0xDB), ("\\", 0xDC), ("]", 0xDD), ("'", 0xDE)):
        k[ch] = (vk, ch)
    for word, ch in (("plus", "="), ("minus", "-"), ("comma", ","), ("period", "."), ("slash", "/")):
        k[word] = (k[ch][0], ch)
    return k


KEYS = _keys()
# combinations Windows keeps for itself, or that would stop normal use of the PC
_RESERVED = {(MOD_CONTROL | MOD_ALT, 0x2E): "Ctrl+Alt+Delete belongs to Windows (security screen).",
             (MOD_WIN, ord("L")): "Win+L locks the PC; Windows keeps it for itself.",
             (MOD_ALT, 0x73): "Alt+F4 closes windows; taking it would stop that working everywhere.",
             (MOD_CONTROL | MOD_SHIFT, 0x1B): "Ctrl+Shift+Esc opens Task Manager; Windows keeps it."}
_TYPING = set(range(0x30, 0x3A)) | set(range(0x41, 0x5B)) | {0x20, 0x0D, 0xBA, 0xBB, 0xBC, 0xBD, 0xBE, 0xBF, 0xC0,
                                                             0xDB, 0xDC, 0xDD, 0xDE}


@dataclass(frozen=True)
class Hotkey:
    mods: int   # MOD_* flags (without MOD_NOREPEAT)
    vk: int     # Windows virtual-key code
    text: str   # tidy name, like "Ctrl+Alt+N"


def parse_hotkey(text, label: str = "Hotkey") -> Hotkey:
    """'ctrl + alt + n', 'Win+Shift+F5', 'Ctrl+Alt+Num1' -> Hotkey. Refuses unknown keys, two main keys, keys
    with no modifier (except F13-F24 and Pause), one-modifier shortcuts on typing keys (Ctrl+C, Alt+F and so
    on, which programs already use) and combinations Windows keeps for itself."""
    raw = " ".join(str(text or "").split())
    if not raw:
        fail(f"Type {label}, like Ctrl+Alt+N.")
    if len(raw) > 60:
        fail(f"{label} is too long. Write it like Ctrl+Alt+N.")
    # split on '+' but keep a '+' key written at the end ("Ctrl+Alt++" is not allowed: write NumPlus)
    parts = [p.strip().lower() for p in re.split(r"\s*\+\s*", raw)]
    if any(not p for p in parts):
        fail(f"{label}: \"{raw}\" has an empty part. Write keys joined by +, like Ctrl+Alt+N "
             "(for the plus key write Plus or NumPlus).")
    mods, keys = 0, []
    for p in parts:
        p2 = p.replace(" ", "")
        if p2 in _MOD_NAMES:
            if mods & _MOD_NAMES[p2]:
                fail(f"{label}: {p.title()} is written twice in \"{raw}\".")
            mods |= _MOD_NAMES[p2]
        elif p2 in KEYS:
            keys.append(KEYS[p2])
        else:
            fail(f"{label}: \"{p}\" is not a key this app knows. Use letters, digits, F1-F24, Num0-Num9, Space, "
                 "Home, End, PageUp, PageDown, Insert, Delete, arrows (Up, Down, Left, Right) or Pause, with "
                 "Ctrl, Alt, Shift or Win.")
    if len(keys) != 1:
        fail(f"{label}: \"{raw}\" needs exactly one main key besides Ctrl, Alt, Shift and Win, like Ctrl+Alt+N.")
    vk, shown = keys[0]
    if (mods, vk) in _RESERVED:
        fail(f"{label}: {_RESERVED[(mods, vk)]}")
    alone_ok = 0x7C <= vk <= 0x87 or vk == 0x13          # F13-F24, Pause: no program uses them
    if not mods and not alone_ok:
        fail(f"{label}: {shown} on its own would stop that key working in other programs. Add Ctrl, Alt or Win, "
             f"like Ctrl+Alt+{shown}.")
    if mods in (MOD_SHIFT, MOD_CONTROL, MOD_ALT) and vk in _TYPING:
        name = dict((m, n) for m, n in _MOD_ORDER)[mods]
        fail(f"{label}: {name}+{shown} is already used by many programs (or for typing). Use two modifier keys, "
             f"like Ctrl+Alt+{shown}, or Win+Shift+{shown}.")
    tidy = "+".join([n for m, n in _MOD_ORDER if mods & m] + [shown])
    return Hotkey(mods, vk, tidy)


def registration_message(hk: Hotkey, error_code: int) -> str:
    """Plain words for a RegisterHotKey failure."""
    if error_code == ERROR_HOTKEY_ALREADY_REGISTERED:
        return f"{hk.text} is already taken by Windows or another program. Choose another combination."
    if error_code == 0:
        return f"{hk.text} could not be registered (Windows gave no reason). Choose another combination."
    return f"{hk.text} could not be registered (Windows error {error_code}). Choose another combination."


# ---------- listening ----------

class _WinBackend:
    """The real Windows calls (user32). Only made on Windows."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self.ctypes, self.wintypes = ctypes, wintypes
        u = ctypes.WinDLL("user32", use_last_error=True)
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        u.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        u.RegisterHotKey.restype = wintypes.BOOL
        u.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
        u.GetMessageW.restype = wintypes.BOOL
        u.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT,
                                   wintypes.UINT]
        u.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.PostThreadMessageW.restype = wintypes.BOOL
        self.u, self.k = u, k

    def thread_id(self) -> int:
        return int(self.k.GetCurrentThreadId())

    def make_queue(self) -> None:
        msg = self.wintypes.MSG()
        self.u.PeekMessageW(self.ctypes.byref(msg), None, WM_USER, WM_USER, 0)   # PM_NOREMOVE: creates the queue

    def register(self, hid: int, hk: Hotkey) -> int:
        """0 when registered, else the Windows error code."""
        if self.u.RegisterHotKey(None, hid, hk.mods | MOD_NOREPEAT, hk.vk):
            return 0
        return self.ctypes.get_last_error() or -1

    def unregister(self, hid: int) -> None:
        self.u.UnregisterHotKey(None, hid)

    def next_message(self) -> tuple[int, int] | None:
        """(message, wParam) of the next message, or None for WM_QUIT or an error."""
        msg = self.wintypes.MSG()
        r = self.u.GetMessageW(self.ctypes.byref(msg), None, 0, 0)
        if r == 0 or r == -1:
            return None
        return int(msg.message), int(msg.wParam)

    def quit(self, thread_id: int) -> None:
        self.u.PostThreadMessageW(thread_id, WM_QUIT, 0, 0)


class HotkeyListener:
    """Register hotkeys on a thread of its own and queue every press.

        listener = HotkeyListener([parse_hotkey("Ctrl+Alt+N")])
        problems = listener.start()          # {hotkey text: message} for the ones that could not be registered
        ...  listener.poll()                 # from tkinter's thread: texts of hotkeys pressed since the last poll
        listener.stop()

    `backend` is for tests; by default the Windows calls are used, and elsewhere start() reports that global
    hotkeys need Windows."""

    def __init__(self, hotkeys: list[Hotkey], backend=None, platform: str | None = None) -> None:
        seen: dict[tuple[int, int], str] = {}
        for hk in hotkeys:
            if (hk.mods, hk.vk) in seen:
                fail(f"{hk.text} is used twice. Give each entry its own hotkey.")
            seen[(hk.mods, hk.vk)] = hk.text
        if len(hotkeys) > MAX_HOTKEYS:
            fail(f"At most {MAX_HOTKEYS} hotkeys can be listened for at once.")
        self.hotkeys = list(hotkeys)
        self.backend = backend
        self.platform = platform or sys.platform
        self.events: queue.Queue[str] = queue.Queue()
        self.problems: dict[str, str] = {}
        self.registered: list[str] = []
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None
        self._tid = 0

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, timeout: float = 5.0) -> dict[str, str]:
        if self.running:
            return dict(self.problems)
        if self.backend is None:
            if self.platform != "win32":
                self.problems = {hk.text: "Global hotkeys work on Windows only." for hk in self.hotkeys}
                return dict(self.problems)
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, name="smallapps-hotkeys", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout):
            self.problems = {hk.text: "Windows did not answer in time; try again." for hk in self.hotkeys}
        return dict(self.problems)

    def _run(self) -> None:
        try:
            be = self._be = self.backend or _WinBackend()
            self._tid = be.thread_id()
            be.make_queue()
            ids: dict[int, Hotkey] = {}
            for i, hk in enumerate(self.hotkeys, 1):
                err = be.register(i, hk)
                if err:
                    self.problems[hk.text] = registration_message(hk, max(err, 0))
                else:
                    ids[i] = hk
                    self.registered.append(hk.text)
        except Exception as e:  # noqa: BLE001 - reported, never raised on a background thread
            self.problems = {hk.text: f"Hotkeys could not be set up ({e})." for hk in self.hotkeys}
            self._ready.set()
            return
        self._ready.set()
        try:
            while True:
                m = be.next_message()
                if m is None:
                    break
                msg, wparam = m
                if msg == WM_HOTKEY and wparam in ids:
                    self.events.put(ids[wparam].text)
        finally:
            for i in ids:
                try:
                    be.unregister(i)
                except Exception:  # noqa: BLE001
                    pass
            self.registered.clear()

    def poll(self) -> list[str]:
        """Hotkeys pressed since the last poll, oldest first. Safe to call from any thread (it only reads the
        queue), meant for tkinter's own thread."""
        out = []
        while True:
            try:
                out.append(self.events.get_nowait())
            except queue.Empty:
                return out

    def stop(self, timeout: float = 2.0) -> None:
        if not self.running:
            return
        be = getattr(self, "_be", None)
        if be is not None:
            be.quit(self._tid)
        self._thread.join(timeout)


def pump(widget, listener: HotkeyListener, on_press: Callable[[str], None], every_ms: int = 100) -> None:
    """Call on_press(hotkey text) on tkinter's own thread for every press, checking every `every_ms` ms with
    widget.after (for apps whose window is not a LiveView). Stops when the widget is destroyed."""
    def tick():
        try:
            for text in listener.poll():
                on_press(text)
        finally:
            try:
                widget.after(every_ms, tick)
            except Exception:  # noqa: BLE001 - the window was closed
                pass
    widget.after(every_ms, tick)


def bring_to_front(win, focus=None) -> None:
    """Show a tkinter window over the others and give it the keyboard (after a hotkey press). On Windows the
    process that received the hotkey may take the foreground, so SetForegroundWindow is used too. Call it from
    tkinter's own thread."""
    try:
        win.deiconify()
        win.lift()
    except Exception:  # noqa: BLE001 - the window is gone
        return
    if sys.platform == "win32":
        try:
            import ctypes
            hwnd = int(win.wm_frame(), 16)
            ctypes.windll.user32.ShowWindow(hwnd, 9)          # SW_RESTORE
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception:  # noqa: BLE001
            pass
    try:
        (focus or win).focus_force()
    except Exception:  # noqa: BLE001
        pass
