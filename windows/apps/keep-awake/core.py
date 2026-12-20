"""Keep Awake core: plan how long to keep the PC from sleeping, and read what else keeps it awake.

The app uses Windows' SetThreadExecutionState, the same switch video players and presentation apps use:
  ES_CONTINUOUS (0x80000000) | ES_SYSTEM_REQUIRED (0x00000001)   the PC does not go to sleep by itself
  + ES_DISPLAY_REQUIRED (0x00000002)                             the screen also stays on
The request lasts while the app keeps it (until the chosen time, Stop, or closing the window). It does not
change any power setting, so nothing needs undoing. Closing a laptop's lid, pressing the power button or
choosing Sleep still puts the PC to sleep; those follow Power Options.
"powercfg /requests" lists other programs and drivers that keep the PC awake (needs administrator rights).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from smallapps_win.spec import Result, fail, number

START, STOP, STATUS = "Start keeping awake", "Stop", "Show status"
ACTIONS = [START, STOP, STATUS]
FOREVER, MINUTES, UNTIL = "Until I stop it", "For a number of minutes", "Until a time of day"
MODES = [FOREVER, MINUTES, UNTIL]
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002
MAX_MINUTES = 7 * 24 * 60
REQUEST_KINDS = ["DISPLAY", "SYSTEM", "AWAYMODE", "EXECUTION", "PERFBOOST", "ACTIVELOCKSCREEN"]


def flags(keep_screen: bool) -> int:
    return ES_CONTINUOUS | ES_SYSTEM_REQUIRED | (ES_DISPLAY_REQUIRED if keep_screen else 0)


def parse_clock(value) -> tuple[int, int]:
    """'17:30', '5:30 pm', '5 PM', '0730', '12:15 am' -> (hour, minute) on a 24-hour clock."""
    t = " ".join(str(value or "").lower().replace(".", "").split())
    if not t:
        fail("Type the time to stay awake until, e.g. 17:30 or 5:30 pm.")
    m = re.fullmatch(r"(\d{1,2})(?:[:h]?(\d{2}))?\s*(am|pm)?", t)
    if not m:
        fail(f"\"{value}\" is not a time. Type it like 17:30 or 5:30 pm.")
    h, mi, ap = int(m[1]), int(m[2] or 0), m[3]
    if mi > 59:
        fail("Minutes must be 0 to 59.")
    if ap:
        if not 1 <= h <= 12:
            fail("With am or pm the hour must be 1 to 12.")
        h = h % 12 + (12 if ap == "pm" else 0)
    elif h > 23:
        fail("The hour must be 0 to 23 (or use am/pm).")
    return h, mi


def plan(v: dict, now: datetime) -> dict:
    """{'end': datetime or None, 'flags': int, 'text': description}."""
    mode = v.get("mode")
    if mode not in MODES:
        fail("Choose how long to stay awake.")
    screen = bool(v.get("keep_screen"))
    if mode == FOREVER:
        end = None
    elif mode == MINUTES:
        mins = int(number(v.get("minutes"), "Minutes", integer=True, minimum=1, maximum=MAX_MINUTES))
        end = now + timedelta(minutes=mins)
    else:
        h, mi = parse_clock(v.get("until"))
        end = now.replace(hour=h, minute=mi, second=0, microsecond=0)
        if end <= now:
            end += timedelta(days=1)
    what = "PC and screen stay on" if screen else "PC stays awake (the screen may still turn off)"
    when = "until you stop it or close this window" if end is None else f"until {clock(end, now)}"
    return {"end": end, "flags": flags(screen), "text": f"{what} {when}"}


def clock(t: datetime, now: datetime) -> str:
    day = "" if t.date() == now.date() else (" tomorrow" if t.date() == (now + timedelta(days=1)).date()
                                            else t.strftime(" %a %d %b"))
    return t.strftime("%H:%M") + day


def duration(seconds: float) -> str:
    s = max(0, int(round(seconds)))
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m = s // 60
    parts = ([f"{d} d"] if d else []) + ([f"{h} h"] if h or d else []) + [f"{m} min"]
    return " ".join(parts)


def power_text(ac_line: int, percent: int) -> str:
    """From GetSystemPowerStatus: ACLineStatus 0 battery, 1 plugged in, 255 unknown; percent 255 unknown."""
    src = {0: "on battery", 1: "plugged in"}.get(ac_line, "power source unknown")
    return src + (f", battery {percent}%" if 0 <= percent <= 100 else "")


def parse_requests(text: str) -> dict[str, list[str]]:
    """Programs and drivers keeping the PC awake, by kind, from 'powercfg /requests'. Each request starts with a
    bracketed tag such as [PROCESS] or [DRIVER] (the 'None.' line is in Windows' language and is ignored)."""
    out: dict[str, list[str]] = {}
    kind = None
    lines = str(text or "").splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        head = s.rstrip(":").upper()
        if s.endswith(":") and head in REQUEST_KINDS:
            kind = head
            out[kind] = []
            continue
        if kind and s.startswith("["):
            out[kind].append(s)
        elif kind and s and out[kind] and not lines[i - 1].strip() == "":
            out[kind][-1] += " — " + s       # the reason line under a request
    return out


def requests_text(req: dict[str, list[str]]) -> str:
    busy = {k: v for k, v in req.items() if v}
    if not busy:
        return "No other program is keeping the PC awake."
    return "\n".join(f"{k}: {line}" for k, items in busy.items() for line in items)


def status(state: dict, now: datetime, power: str, requests: str | None) -> Result:
    """state: {'active': bool, 'end': datetime|None, 'started': datetime|None, 'text': str}."""
    active = state.get("active")
    end = state.get("end")
    items = [("Keeping awake", "yes" if active else "no")]
    if active:
        items.append(("Plan", state.get("text", "")))
        if state.get("started"):
            items.append(("Awake for", duration((now - state["started"]).total_seconds())))
        items.append(("Time left", "until you stop it" if end is None else duration((end - now).total_seconds())))
    items.append(("Power", power))
    note = ""
    if active and power.startswith("on battery"):
        note = "On battery the PC keeps using power while awake; plug in for long downloads."
    return Result(items=items, text=requests, note=note)
