"""Screen Locker Timer — lock the PC after a few minutes without mouse or keyboard use, or after a countdown."""
import os
import threading
from datetime import datetime, timedelta

import core
from smallapps_win.spec import Input, fail

_state = {"mode": None, "stop": None, "watcher": None, "idle": None, "end": None, "started": None, "error": "",
          "warned": False}
_lock = threading.Lock()


def _user32():
    if os.name != "nt":
        fail("Screen Locker Timer locks Windows; it works on Windows only.")
    import ctypes

    return ctypes.windll.user32


def _idle(u) -> float:
    import ctypes
    from ctypes import wintypes

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(info)
    if not u.GetLastInputInfo(ctypes.byref(info)):
        raise OSError("GetLastInputInfo failed")
    k = ctypes.windll.kernel32
    k.GetTickCount.restype = wintypes.DWORD
    return core.idle_seconds(k.GetTickCount(), info.dwTime)


def _beep():
    try:
        import winsound
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    except (ImportError, RuntimeError):
        pass


def _lock_now(u) -> bool:
    return bool(u.LockWorkStation())


def _run(stop):
    u = _user32()
    while not stop.wait(1):
        with _lock:
            if _state["stop"] is not stop:
                return
            mode = _state["mode"]
        try:
            if mode == core.WATCH:
                idle = _idle(u)
                with _lock:
                    _state["idle_now"] = idle
                    act = _state["watcher"].step(idle)
            else:
                with _lock:
                    act = core.countdown_step(datetime.now(), _state["end"], _state["warn"], _state["warned"])
                    if act == core.WARN:
                        _state["warned"] = True
            if act == core.WARN:
                _beep()
            elif act == core.LOCK:
                if not _lock_now(u):
                    with _lock:
                        _state["error"] = "Windows did not lock (LockWorkStation failed)."
                if mode == core.COUNTDOWN:
                    with _lock:
                        _state.update(mode=None, stop=None)
                    return
        except Exception as e:  # keep watching; show the problem in Status
            with _lock:
                _state["error"] = str(e)


def _stop() -> bool:
    with _lock:
        stop = _state["stop"]
        _state.update(mode=None, stop=None, watcher=None, end=None)
    if stop:
        stop.set()
        return True
    return False


def confirm(v: dict):
    p = core.plan(v)
    if p["action"] in (core.WATCH, core.COUNTDOWN):
        return core.describe(p, datetime.now())
    return None


def compute(v: dict):
    p = core.plan(v)
    u = _user32()
    now = datetime.now()
    if p["action"] == core.NOW:
        if not _lock_now(u):
            fail("Windows did not lock. Press Win+L instead.")
        return core.Result(items=[("Locked", now.strftime("%H:%M:%S"))])
    if p["action"] == core.STOP:
        was = _stop()
        return core.Result(items=[("Stopped", "yes: the PC will not be locked by this app" if was else
                                   "it was not running")])
    if p["action"] == core.STATUS:
        with _lock:
            st = dict(_state)
        idle = _idle(u) if st.get("mode") == core.WATCH else None
        return core.status(st, idle, now)
    _stop()
    stop = threading.Event()
    with _lock:
        _state.update(mode=p["action"], stop=stop, started=now, error="", warned=False, warn=p["warn"],
                      idle=p["idle"],
                      watcher=core.Watcher(p["idle"] * 60, p["warn"]) if p["action"] == core.WATCH else None,
                      end=now + timedelta(minutes=p["countdown"]) if p["action"] == core.COUNTDOWN else None)
        st = dict(_state)
    threading.Thread(target=_run, args=(stop,), daemon=True).start()
    res = core.status(st, _idle(u) if p["action"] == core.WATCH else None, now)
    return res


SPEC = {
    "slug": "screen-locker-timer",
    "name": "Screen Locker Timer",
    "tagline": "Lock screen after inactivity",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.WATCH, options=core.ACTIONS),
        Input("minutes", "Lock after (minutes without input)", "number", value="5", help="1 to 240"),
        Input("countdown", "Countdown (minutes)", "number", value="30",
              help="For 'Lock once after a countdown': 1 to 1440, locks even if someone is using the PC"),
        Input("warn", "Warning beep (seconds before)", "number", value="15", help="0 = no beep; up to 120"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
