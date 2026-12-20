"""Uptime Tracker — how long the PC has been on, and how long it was on each day."""
import ctypes
import os
import subprocess
from datetime import datetime

import core
from smallapps_win.spec import Input, fail, number


def _counters():
    k = ctypes.windll.kernel32
    k.GetTickCount64.restype = ctypes.c_ulonglong
    tick = int(k.GetTickCount64())
    unbiased = ctypes.c_ulonglong(0)
    ok = k.QueryUnbiasedInterruptTime(ctypes.byref(unbiased))
    return tick, int(unbiased.value) if ok else None


def _events(days):
    args = ["wevtutil", "qe", "System", "/q:" + core.query(days), "/f:xml", "/e:Events", "/c:5000"]
    try:
        done = subprocess.run(args, capture_output=True, timeout=60,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        fail("Reading the event log took too long. Try fewer days.")
    except OSError as e:
        fail(f"wevtutil could not run ({e}).")
    raw = done.stdout or b""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("oem", errors="replace")
    if done.returncode != 0:
        return ""          # the counters still work; the note says the history is missing
    return text


def compute(v: dict):
    if os.name != "nt":
        fail("Uptime Tracker reads Windows' uptime and event log; it works on Windows only.")
    days = int(number(v.get("days"), "Days of history", integer=True, minimum=1, maximum=core.MAX_DAYS))
    now = datetime.now().astimezone()
    tick, unbiased = _counters()
    return core.run(v, now, tick, unbiased, _events(days), now.tzinfo)


SPEC = {
    "slug": "uptime-tracker",
    "name": "Uptime Tracker",
    "tagline": "How long the PC has been on",
    "button": "Show",
    "inputs": [
        Input("view", "Show", "select", value=core.DAILY, options=core.VIEWS),
        Input("days", "Days of history", "number", value="7", help="1 to 60 days from the Windows event log"),
        Input("clock12", "12-hour clock (2:30 PM)", "check", value=True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
