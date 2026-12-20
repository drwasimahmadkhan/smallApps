"""Keep Awake — stop the PC from sleeping for a while, until a time, or until you stop it."""
import ctypes
import os
import subprocess
import threading
from datetime import datetime

import core
from smallapps_win.spec import Input, fail

_state = {"active": False, "end": None, "started": None, "text": "", "thread": None, "stop": None}
_lock = threading.Lock()


def _kernel32():
    if os.name != "nt":
        fail("Keep Awake uses a Windows power switch; it works on Windows only.")
    k = ctypes.windll.kernel32
    k.SetThreadExecutionState.argtypes = [ctypes.c_uint]
    k.SetThreadExecutionState.restype = ctypes.c_uint
    return k


def _keeper(flags, end, stop):
    k = _kernel32()
    k.SetThreadExecutionState(flags)
    try:
        while not stop.is_set():
            left = None if end is None else (end - datetime.now()).total_seconds()
            if left is not None and left <= 0:
                break
            stop.wait(30 if left is None else min(30, left))
            k.SetThreadExecutionState(flags)       # refresh, as Windows media players do
    finally:
        k.SetThreadExecutionState(core.ES_CONTINUOUS)   # back to normal: the PC may sleep again
        with _lock:
            if _state["stop"] is stop:
                _state.update(active=False, end=None, started=None, text="", thread=None, stop=None)


def _stop():
    with _lock:
        stop, thread = _state["stop"], _state["thread"]
    if stop:
        stop.set()
        thread.join(timeout=5)
        return True
    return False


class _PowerStatus(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte), ("BatteryLifePercent", ctypes.c_ubyte),
                ("SystemStatusFlag", ctypes.c_ubyte), ("BatteryLifeTime", ctypes.c_ulong),
                ("BatteryFullLifeTime", ctypes.c_ulong)]


def _power():
    s = _PowerStatus()
    if not _kernel32().GetSystemPowerStatus(ctypes.byref(s)):
        return "power source unknown"
    return core.power_text(s.ACLineStatus, s.BatteryLifePercent)


def _requests():
    try:
        done = subprocess.run(["powercfg", "/requests"], capture_output=True, timeout=20,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return "Could not run powercfg /requests."
    raw = done.stdout or b""
    try:
        text = raw.decode("oem")
    except (LookupError, UnicodeDecodeError):
        text = raw.decode("cp437", errors="replace")
    if done.returncode != 0:
        return "Run the app as administrator to also see which other programs keep the PC awake."
    return core.requests_text(core.parse_requests(text))


def compute(v: dict):
    action = v.get("action")
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    now = datetime.now()
    if action == core.START:
        p = core.plan(v, now)          # check the input before anything is switched
        _kernel32()
        _stop()
        stop = threading.Event()
        t = threading.Thread(target=_keeper, args=(p["flags"], p["end"], stop), daemon=True)
        with _lock:
            _state.update(active=True, end=p["end"], started=now, text=p["text"], thread=t, stop=stop)
        t.start()
    elif action == core.STOP:
        _kernel32()
        was = _stop()
        res = core.status(dict(_state), now, _power(), None)
        res.items.insert(0, ("Stopped", "yes: the PC can sleep normally again" if was else "it was not running"))
        return res
    res = core.status(dict(_state), now, _power(), _requests() if action == core.STATUS else None)
    if action == core.START:
        res.note = (res.note + " " if res.note else "") + ("Keep this window open (you can minimise it); closing it "
                                                           "ends Keep Awake. The lid and power button still work.")
    return res


SPEC = {
    "slug": "keep-awake",
    "name": "Keep Awake",
    "tagline": "Stop the PC from sleeping",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.START, options=core.ACTIONS),
        Input("mode", "How long", "select", value=core.MINUTES, options=core.MODES),
        Input("minutes", "Minutes", "number", value="60", help="For 'a number of minutes': 1 to 10080 (a week)"),
        Input("until", "Until (time of day)", value="17:30", help="For 'until a time': e.g. 17:30 or 5:30 pm; "
                                                                  "a time already past today means tomorrow"),
        Input("keep_screen", "Keep the screen on too", "check", value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
