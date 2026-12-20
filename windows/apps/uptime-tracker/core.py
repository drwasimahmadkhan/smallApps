"""Uptime Tracker core: how long the PC has been on since it started, and how long it was on each day.

Uptime since start comes from Windows' own counters:
  GetTickCount64              milliseconds since Windows started, sleep included (what Task Manager shows)
  QueryUnbiasedInterruptTime  the same without time spent asleep (units of 100 ns)
History comes from the System event log (read with "wevtutil qe System /f:xml", no admin rights needed):
  Kernel-General 12 Windows started          Kernel-General 13 Windows shut down
  Kernel-Power 42 going to sleep/hibernate   Power-Troubleshooter 1 woke up (gives the sleep and wake times)
  Kernel-Power 41 / EventLog 6008            the previous run ended unexpectedly (crash or power cut)
Each "on" period runs from a start or wake to the next shutdown or sleep. A period whose end Windows did not
log (crash or power cut) is listed but not added to the totals, so totals never include guessed time.
With Fast Startup (Windows' default), Shut down is really a hibernate: Task Manager's uptime keeps counting
across it, but this app ends the period at that hibernate and starts a new one at the next power-on.
Times are shown in the PC's time zone; event log times are stored in UTC.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone, tzinfo

from smallapps_win.spec import Result, fail, number

DAILY, PERIODS, EVENTS = "Time on per day", "On periods", "Start, sleep and shutdown events"
VIEWS = [DAILY, PERIODS, EVENTS]
MAX_DAYS = 60
NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
KINDS = {
    ("microsoft-windows-kernel-general", 12): ("on", "Windows started"),
    ("microsoft-windows-kernel-general", 13): ("off", "Windows shut down"),
    ("microsoft-windows-kernel-power", 42): ("off", "Went to sleep or hibernate (also Fast Startup shutdown)"),
    ("microsoft-windows-power-troubleshooter", 1): ("on", "Woke up"),
    ("microsoft-windows-kernel-power", 41): ("crash", "Restarted after an unexpected stop"),
    ("eventlog", 6008): ("crash", "The previous shutdown was unexpected"),
}


@dataclass
class Event:
    time: datetime             # UTC
    kind: str                  # on, off, crash
    text: str
    data: dict = field(default_factory=dict)


@dataclass
class Period:
    start: datetime
    end: datetime | None       # None: Windows did not log the end
    how: str
    ongoing: bool = False


def query(days: int) -> str:
    """The wevtutil XPath filter for the last `days` days of these events."""
    ms = int(days) * 86_400_000
    return ("*[System[TimeCreated[timediff(@SystemTime) <= " + str(ms) + "] and ("
            "(Provider[@Name='Microsoft-Windows-Kernel-General'] and (EventID=12 or EventID=13)) or "
            "(Provider[@Name='Microsoft-Windows-Kernel-Power'] and (EventID=41 or EventID=42)) or "
            "(Provider[@Name='Microsoft-Windows-Power-Troubleshooter'] and EventID=1) or "
            "(Provider[@Name='EventLog'] and EventID=6008))]]")


def parse_time(text: str) -> datetime | None:
    """'2026-12-17T04:01:22.1234567Z' (event log UTC, 7 decimals) -> aware datetime in UTC."""
    m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z?$", str(text or "").strip())
    if not m:
        return None
    t = datetime.strptime(m[1], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    return t + timedelta(microseconds=int((m[2] or "0")[:6].ljust(6, "0")))


def parse_events(xml_text: str) -> list[Event]:
    """Events from 'wevtutil qe System /f:xml /e:Events' (a root element is added if it is missing)."""
    t = str(xml_text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    if not t.startswith("<Events"):
        t = "<Events>" + t + "</Events>"
    try:
        root = ET.fromstring(t)
    except ET.ParseError:
        fail("Windows gave an unreadable event list. Try again.")
    out = []
    for ev in root.iter(NS + "Event"):
        sysn = ev.find(NS + "System")
        if sysn is None:
            continue
        prov = sysn.find(NS + "Provider")
        eid = sysn.find(NS + "EventID")
        tc = sysn.find(NS + "TimeCreated")
        if prov is None or eid is None or tc is None or not (eid.text or "").strip().isdigit():
            continue
        key = (str(prov.get("Name", "")).lower(), int(eid.text))
        when = parse_time(tc.get("SystemTime"))
        if key not in KINDS or when is None:
            continue
        data = {d.get("Name"): (d.text or "").strip() for d in ev.iter(NS + "Data") if d.get("Name")}
        kind, text = KINDS[key]
        if kind == "on" and key[0].endswith("troubleshooter"):
            when = parse_time(data.get("WakeTime")) or when
        out.append(Event(when, kind, text, data))
    return sorted(out, key=lambda e: e.time)


def periods(events: list[Event], now: datetime, since: datetime | None = None) -> list[Period]:
    """'On' periods from the events in time order. The last open period runs until now. When the first event
    read is a shutdown or sleep, the PC was already on when the time window began (`since`)."""
    out: list[Period] = []
    cur: Period | None = None
    if since is not None and events and events[0].kind == "off" and events[0].time > since:
        cur = Period(since, None, "")
    for e in events:
        if e.kind == "on":
            sleep = parse_time(e.data.get("SleepTime")) if e.text == "Woke up" else None
            if cur is not None:
                if sleep is not None and cur.start <= sleep <= e.time:
                    cur.end, cur.how = sleep, "went to sleep"          # sleep event missing; the wake says when
                else:
                    cur.end, cur.how = None, "end not logged"
                out.append(cur)
            cur = Period(e.time, None, "")
        elif e.kind == "off" and cur is not None:
            cur.end = e.time
            cur.how = "shut down" if e.text == "Windows shut down" else "sleep, hibernate or Fast Startup shutdown"
            out.append(cur)
            cur = None
    if cur is not None:
        cur.end, cur.how, cur.ongoing = now, "still on", True
        out.append(cur)
    for p in out:
        if p.end is None:
            p.how = "ended unexpectedly (crash, power cut or end not logged)"
    return out


def split_by_day(p: Period, tz: tzinfo) -> dict:
    """Seconds of one period on each local calendar day."""
    out: dict = {}
    if p.end is None or p.end <= p.start:
        return out
    a, b = p.start.astimezone(tz), p.end.astimezone(tz)
    while a < b:
        next_midnight = datetime(a.year, a.month, a.day, tzinfo=a.tzinfo) + timedelta(days=1)
        stop = min(b, next_midnight)
        out[a.date()] = out.get(a.date(), 0) + (stop - a).total_seconds()
        a = stop
    return out


def hm(seconds: float) -> str:
    s = int(round(max(0, seconds)))
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m = s // 60
    return (f"{d} d " if d else "") + f"{h} h {m:02d} min"


def fmt(t: datetime, tz: tzinfo, clock12: bool) -> str:
    lt = t.astimezone(tz)
    return lt.strftime("%a %d %b %Y, ") + (lt.strftime("%I:%M %p").lstrip("0") if clock12 else lt.strftime("%H:%M"))


def run(v: dict, now: datetime, tick_ms: int, unbiased_100ns: int | None, events_xml: str, tz: tzinfo) -> Result:
    days = int(number(v.get("days"), "Days of history", integer=True, minimum=1, maximum=MAX_DAYS))
    view = v.get("view")
    if view not in VIEWS:
        fail("Choose what to show.")
    if now.tzinfo is None:
        fail("The current time needs a time zone.")
    if not isinstance(tick_ms, int) or tick_ms < 0:
        fail("Windows did not report how long it has been running.")
    clock12 = bool(v.get("clock12"))
    boot = now - timedelta(milliseconds=tick_ms)
    events = parse_events(events_xml)
    since = now - timedelta(days=days)
    all_ps = periods([e for e in events if e.time >= since], now, since)
    if not any(p.ongoing for p in all_ps) and (not events or events[-1].time <= boot):
        # nothing logged since this start (log cleared or off): the uptime counter still says when it started
        # the awake counter leaves out sleep, so the total is right even if the PC slept since it started
        awake = timedelta(microseconds=unbiased_100ns // 10) if unbiased_100ns is not None and unbiased_100ns >= 0 \
            else now - boot
        all_ps.append(Period(max(boot, now - awake), now, "still on (from Windows' uptime counter)", ongoing=True))
    ps = [p for p in all_ps if (p.end or p.start) >= since]
    by_day: dict = {}
    for p in ps:
        for d, s in split_by_day(p, tz).items():
            by_day[d] = by_day.get(d, 0) + s
    first_day = (now - timedelta(days=days - 1)).astimezone(tz).date()
    today = now.astimezone(tz).date()
    day_list = [first_day + timedelta(days=i) for i in range((today - first_day).days + 1)]
    total = sum(by_day.get(d, 0) for d in day_list)
    items = [("Uptime", hm(tick_ms / 1000) + " (since Windows started, sleep included)"),
             ("Started", fmt(boot, tz, clock12))]
    if unbiased_100ns is not None and unbiased_100ns >= 0:
        items.append(("Awake since start", hm(unbiased_100ns / 10_000_000) + " (sleep not counted)"))
    wakes = [e for e in events if e.text == "Woke up" and e.time >= boot]
    if wakes:
        items.append(("Last woke up", fmt(wakes[-1].time, tz, clock12)))
    items += [("On today", hm(by_day.get(today, 0))),
              (f"On in the last {days} day{'s' if days > 1 else ''}",
               f"{hm(total)} (average {hm(total / len(day_list))} a day)")]
    unknown = sum(p.end is None for p in ps)
    note = ("Fast Startup makes Shut down a hibernate, so 'Started' can be days ago; Restart starts Windows afresh. "
            if boot < now - timedelta(days=2) else "")
    if unknown:
        note += (f"{unknown} period{'s' if unknown > 1 else ''} ended without a logged time (crash or power cut) and "
                 f"{'are' if unknown > 1 else 'is'} not counted. ")
    if not events:
        note += "The event log has no start or sleep events for these days (it may have been cleared)."
    if view == DAILY:
        rows = [[d.strftime("%a %d %b %Y"), hm(by_day.get(d, 0)),
                 sum(1 for p in ps if d in split_by_day(p, tz))] for d in reversed(day_list)]
        return Result(items=items, columns=["Day", "Time on", "On periods"], rows=rows, note=note.strip())
    if view == PERIODS:
        rows = [[fmt(p.start, tz, clock12), fmt(p.end, tz, clock12) if p.end else "not logged",
                 hm((p.end - p.start).total_seconds()) if p.end else "?", p.how] for p in reversed(ps)]
        return Result(items=items, columns=["On from", "Until", "Length", "How it ended"], rows=rows, note=note.strip())
    rows = [[fmt(e.time, tz, clock12), e.text] for e in reversed(events) if e.time >= since]
    return Result(items=items, columns=["Time", "Event"], rows=rows, note=note.strip())
