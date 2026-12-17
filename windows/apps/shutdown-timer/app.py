"""Shutdown Timer — schedule a shutdown, restart, sleep or hibernate, or cancel one."""
import os
import subprocess
import threading
from datetime import datetime

import core
from smallapps_win.spec import Input, fail

_timer = {"t": None}   # this app's own sleep/hibernate timer


def confirm(v: dict):
    if v.get("preview"):
        return None
    p = core.plan(v, datetime.now())
    if p["action"] == core.CANCEL:
        return None
    extra = " Save your work first: Windows closes open programs without asking." \
        if p["action"] in (core.SHUTDOWN, core.RESTART) else " Keep this window open until then."
    return core.describe(p, datetime.now()) + "?" + extra


def _suspend(hibernate: bool) -> None:
    import ctypes
    ctypes.windll.powrprof.SetSuspendState(bool(hibernate), False, False)


def _stop_timer() -> bool:
    t = _timer["t"]
    _timer["t"] = None
    if t is not None and t.is_alive():
        t.cancel()
        return True
    return False


def compute(v: dict):
    now = datetime.now()
    p = core.plan(v, now)
    if v.get("preview"):
        return core.result(p, now, "not started (only showing the plan)")
    if os.name != "nt":
        return core.result(p, now, "not started: this works on Windows only")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if p["action"] == core.CANCEL:
        stopped = _stop_timer()
        done = subprocess.run(p["command"], capture_output=True, creationflags=flags, timeout=30)
        if done.returncode == 0:
            status = "Windows' scheduled shutdown/restart was cancelled"
        elif done.returncode == 1116:   # ERROR_SHUTDOWN_NOT_IN_PROGRESS
            status = "no shutdown or restart was scheduled in Windows"
        else:
            status = f"shutdown /a ended with code {done.returncode}"
        if stopped:
            status += "; this app's sleep/hibernate timer was stopped"
        return core.result(p, now, status)
    if p["command"]:
        done = subprocess.run(p["command"], capture_output=True, creationflags=flags, timeout=30)
        if done.returncode == 1190:     # ERROR_SHUTDOWN_IS_SCHEDULED
            fail("A shutdown or restart is already scheduled. Cancel it first, then set the new one.")
        if done.returncode != 0:
            err = (done.stderr or done.stdout or b"").decode("cp437", errors="replace").strip()
            fail(f"Windows did not accept the command (code {done.returncode}). {err}".strip())
        return core.result(p, now, "started: Windows will do it at that time")
    _stop_timer()
    t = threading.Timer(max(1, p["seconds"]), _suspend, args=(p["action"] == core.HIBERNATE,))
    t.daemon = True
    t.start()
    _timer["t"] = t
    return core.result(p, now, "started: keep this window open (you can minimise it)")


SPEC = {
    "slug": "shutdown-timer",
    "name": "Shutdown Timer",
    "tagline": "Schedule shutdown, restart or sleep",
    "button": "Start",
    "inputs": [
        Input("action", "What should the computer do", "select", value=core.SHUTDOWN, options=core.ACTIONS),
        Input("when", "When", "select", value=core.AFTER, options=core.WHEN),
        Input("delay", "After (minutes, or h:mm)", value="60", help="e.g. 30, 1:30, 90m, 1h 30m. 0 = now"),
        Input("time", "At (time of day)", value="23:30", help="e.g. 23:30 or 11:30 pm; a past time means tomorrow"),
        Input("message", "Message in Windows' warning (optional)", help="Shut down and restart only"),
        Input("force", "Close programs without asking (for 'now')", "check", value=False,
              help="Timed shutdowns always close programs; this only matters with a delay of 0"),
        Input("preview", "Only show the plan, do not start", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
