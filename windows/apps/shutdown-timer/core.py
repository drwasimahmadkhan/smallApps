"""Shutdown Timer core: work out when, and build the Windows command, for a timed shutdown, restart,
sleep or hibernate.

Shut down and restart use Windows' own timer (shutdown /s or /r /t SECONDS), so they happen even if this
app is closed, and Windows shows its usual warning before the time. They can be cancelled with
"Cancel a scheduled shutdown or restart" (shutdown /a) until the moment they run. Note: Windows treats any
timed shutdown as forced (/f), so unsaved work in open programs is lost; save first.

Windows has no built-in timer for sleep or hibernate, so for those the app itself waits and then asks
Windows to sleep: this window must stay open (it may be minimised) until then.

A time of day that has already passed today means the same time tomorrow.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from smallapps_win.spec import Result, fail

SHUTDOWN, RESTART, SLEEP, HIBERNATE, CANCEL = ("Shut down", "Restart", "Sleep", "Hibernate",
                                               "Cancel a scheduled shutdown or restart")
ACTIONS = [SHUTDOWN, RESTART, SLEEP, HIBERNATE, CANCEL]
AFTER, AT = "After a delay", "At a time of day"
WHEN = [AFTER, AT]
MAX_SECONDS = 7 * 24 * 3600
MAX_MESSAGE = 500   # shutdown /c takes up to 512 characters


def delay_seconds(text) -> int:
    """'30' (minutes), '1:30' (h:mm), '90m', '1h 30m', '2 hours', '45 sec' -> seconds."""
    t = " ".join(str(text or "").lower().split())
    if not t:
        fail("Type how long to wait, like 30 (minutes), 1:30 (1 hour 30 minutes) or 2h.")
    m = re.fullmatch(r"(\d{1,3}):([0-5]\d)", t)
    if m:
        secs = int(m[1]) * 3600 + int(m[2]) * 60
    elif re.fullmatch(r"\d{1,6}(?:\.\d+)?", t):
        secs = round(float(t) * 60)
    else:
        units = {"h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600, "m": 60, "min": 60,
                 "mins": 60, "minute": 60, "minutes": 60, "s": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1}
        parts = re.findall(r"(\d+(?:\.\d+)?)\s*([a-z]+)", t)
        if not parts or re.sub(r"(\d+(?:\.\d+)?)\s*([a-z]+)", "", t).strip(" ,and") != "" or \
                any(u not in units for _, u in parts):
            fail(f"\"{text}\" is not a length of time. Write 30 (minutes), 1:30, 90m or 1h 30m.")
        secs = round(sum(float(n) * units[u] for n, u in parts))
    if secs > MAX_SECONDS:
        fail("The wait can be at most 7 days.")
    return secs


def clock_time(text, now: datetime) -> datetime:
    """'23:30', '11:30 pm', '11 pm', '7am' -> the next time it is that time (today, or tomorrow if past)."""
    t = " ".join(str(text or "").lower().replace(".", "").split())
    if not t:
        fail("Type the time of day, like 23:30 or 11:30 pm.")
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", t)
    if not m or (m[2] is None and m[3] is None):
        fail(f"\"{text}\" is not a time of day. Write 23:30, 11:30 pm or 11 pm.")
    h, mi = int(m[1]), int(m[2] or 0)
    if m[3]:
        if not 1 <= h <= 12:
            fail(f"\"{text}\": with am/pm the hour is 1 to 12.")
        h = h % 12 + (12 if m[3] == "pm" else 0)
    if h > 23 or mi > 59:
        fail(f"\"{text}\" is not a time of day (hours 0-23, minutes 0-59).")
    at = now.replace(hour=h, minute=mi, second=0, microsecond=0)
    if at <= now:
        at += timedelta(days=1)
    return at


def span(secs: int) -> str:
    """5400 -> '1 h 30 min'; 45 -> '45 s'."""
    if secs < 60:
        return f"{secs} s"
    d, rest = divmod(secs, 86400)
    h, rest = divmod(rest, 3600)
    mi, s = divmod(rest, 60)
    parts = [f"{d} day{'s' if d > 1 else ''}" if d else "", f"{h} h" if h else "", f"{mi} min" if mi else "",
             f"{s} s" if s and not d and not h else ""]
    return " ".join(p for p in parts if p)


def message(text) -> str:
    t = " ".join(str(text or "").split())
    if len(t) > MAX_MESSAGE:
        fail(f"The message is too long (at most {MAX_MESSAGE} characters).")
    if '"' in t:
        fail("Leave double quotes out of the message.")
    return t


def plan(v: dict, now: datetime) -> dict:
    """What will happen: action, seconds to wait, the clock time, and the shutdown.exe command (or None
    for sleep/hibernate, which the app times itself)."""
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what the computer should do.")
    if action == CANCEL:
        return {"action": action, "seconds": 0, "at": now, "command": ["shutdown", "/a"]}
    when = v.get("when", AFTER)
    if when == AT:
        at = clock_time(v.get("time"), now)
        secs = int((at - now).total_seconds() + 0.999)
    elif when == AFTER:
        secs = delay_seconds(v.get("delay"))
        at = now + timedelta(seconds=secs)
    else:
        fail("Choose when.")
    msg = message(v.get("message"))
    cmd = None
    if action in (SHUTDOWN, RESTART):
        cmd = ["shutdown", "/s" if action == SHUTDOWN else "/r", "/t", str(secs)]
        if msg:
            cmd += ["/c", msg]
        if v.get("force") and secs == 0:
            cmd.append("/f")       # with a delay Windows already forces programs to close
    elif action == HIBERNATE and secs == 0:
        cmd = ["shutdown", "/h"]
    return {"action": action, "seconds": secs, "at": at, "command": cmd, "message": msg}


def describe(p: dict, now: datetime) -> str:
    if p["action"] == CANCEL:
        return "Cancel the shutdown or restart that Windows has scheduled"
    when = "now" if p["seconds"] == 0 else f"at {p['at']:%H:%M} " + \
        ("today" if p["at"].date() == now.date() else "tomorrow" if p["at"].date() == now.date() + timedelta(days=1)
         else f"on {p['at']:%a %d %b}") + f" (in {span(p['seconds'])})"
    return f"{p['action']} this computer {when}"


def result(p: dict, now: datetime, started: str) -> Result:
    items = [("Planned", describe(p, now)), ("Status", started)]
    if p["action"] != CANCEL:
        items.append(("Time now", f"{now:%H:%M:%S}"))
        items.append(("Happens at", f"{p['at']:%a %d %b %Y, %H:%M:%S}"))
    cmd = " ".join(f'"{c}"' if " " in c else c for c in p["command"]) if p["command"] else \
        "(this app keeps the time: keep its window open)"
    items.append(("Command", cmd))
    rows = []
    if p["action"] in (SHUTDOWN, RESTART):
        rows = [["Cancel it", "Run this app again with 'Cancel a scheduled shutdown or restart', or type shutdown /a"],
                ["Unsaved work", "Windows closes programs without asking at a timed shutdown: save your work"],
                ["Warning", "Windows shows a notice before the time"]]
    elif p["action"] in (SLEEP, HIBERNATE):
        rows = [["Keep this window open", "The timer runs inside this app; closing the app cancels it"],
                ["Cancel it", "Choose 'Cancel a scheduled shutdown or restart' (it also stops this app's timer)"]]
        if p["action"] == HIBERNATE:
            rows.append(["Hibernate must be on", "If hibernation is turned off in Windows the computer will not "
                                                 "hibernate; 'powercfg /a' shows what is available"])
    return Result(items=items, columns=["Tip", "Details"] if rows else [], rows=rows)
