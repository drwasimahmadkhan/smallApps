"""Countdown Widget core: time left until an event, working days before it, and a small always-on-top
countdown window.

Times are wall-clock times on this PC. In places with summer time an hour can be gained or lost across a
clock change; Pakistan has none. Public holidays are not known to the app, so "working days" leaves out only
the weekend days chosen.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta

from smallapps_win.live import Display, LiveView, Tick, parse_date_time
from smallapps_win.spec import Result, fail

WEEKENDS = {"Saturday and Sunday": {5, 6}, "Sunday only": {6}, "Friday and Saturday": {4, 5},
            "Friday only": {4}, "No weekend": set()}
WEEKEND_NAMES = list(WEEKENDS)
MILESTONES = (100, 50, 30, 14, 7, 3, 1)
MAX_YEARS = 100
MAX_NAME = 80


def check_name(name: str) -> str:
    n = " ".join(str(name or "").split())
    if not n:
        fail("Type what the event is, e.g. Eid holidays or Exam day.")
    if len(n) > MAX_NAME:
        fail(f"Keep the event name to {MAX_NAME} characters.")
    return n


def check_event(text: str, now: datetime) -> datetime:
    ev = parse_date_time(text, "Event date and time", need_time=False)
    if abs((ev - now).days) > MAX_YEARS * 366:
        fail(f"Choose an event within {MAX_YEARS} years of today.")
    return ev


def plural(n: int, word: str) -> str:
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def split(seconds: int) -> tuple[int, int, int, int]:
    d, rest = divmod(seconds, 86400)
    h, rest = divmod(rest, 3600)
    m, s = divmod(rest, 60)
    return d, h, m, s


def words(seconds: int) -> str:
    """90061 -> '1 day 1 h 1 min' (seconds are left out from a minute up)."""
    d, h, m, s = split(seconds)
    if seconds < 60:
        return f"{s} s"
    parts = ([f"{d:,} day" + ("s" if d != 1 else "")] if d else []) + ([f"{h} h"] if h else []) + \
            ([f"{m} min"] if m else [])
    return " ".join(parts)


def working_days_between(start: date, end: date, weekend: set) -> int:
    """Days strictly after `start` and strictly before `end` that are not weekend days."""
    n = (end - start).days - 1
    if n <= 0:
        return 0
    full, extra = divmod(n, 7)
    count = full * (7 - len(weekend))
    first = start + timedelta(days=1 + full * 7)
    count += sum(1 for i in range(extra) if (first + timedelta(days=i)).weekday() not in weekend)
    return count


def plan(name: str, when: str, now: datetime, weekend: str) -> Result:
    name = check_name(name)
    if weekend not in WEEKENDS:
        fail("Choose which days are the weekend.")
    ev = check_event(when, now)
    secs = (ev - now).total_seconds()
    left = math.ceil(secs) if secs > 0 else 0
    if secs <= 0:
        ago = int(-secs)
        items = [("Status", f"{name} was {words(ago)} ago" if ago >= 60 else f"{name} is now"),
                 ("Event", f"{ev:%A %d %B %Y, %H:%M}"),
                 ("Days since", f"{(now.date() - ev.date()).days:,}")]
        return Result(items=items, columns=["Milestone", "Date"], rows=[],
                      note="The event has passed, so there are no milestones left.")
    d, h, m, s = split(left)
    wd = working_days_between(now.date(), ev.date(), WEEKENDS[weekend])
    rows = []
    for n in MILESTONES:
        day = ev.date() - timedelta(days=n)
        if day > now.date():
            rows.append([f"{n} day{'s' if n != 1 else ''} to go", f"{day:%a %d %b %Y}"])
    items = [("Time left", words(left)),
             ("Event", f"{name}: {ev:%A %d %B %Y, %H:%M}"),
             ("Days, hours, minutes", f"{d:,} d {h} h {m} min"),
             ("Total hours", f"{left / 3600:,.1f}"),
             ("Weeks", f"{plural(d // 7, 'week')} {plural(d % 7, 'day')}"),
             ("Nights to go", f"{(ev.date() - now.date()).days:,}"),
             (f"Working days in between ({weekend.lower()} off)", f"{wd:,}")]
    return Result(items=items, columns=["Milestone", "Date"], rows=rows,
                  note="Working days skip only the weekend days chosen, not public holidays. "
                       "The live countdown runs only while its window is open.")


class CountdownView(LiveView):
    """Big countdown to one event; turns green and chimes once when the time comes (if the window is open)."""
    buttons = ()
    tick_ms = 250
    big_font = 50
    on_top = True

    def __init__(self, name: str, event: datetime, weekend: set):
        self.name, self.event, self.weekend = name, event, weekend
        self.title = f"Countdown: {name}"
        self.last_left: float | None = None

    def render(self, t: Tick) -> Display:
        left = (self.event - t.local).total_seconds()
        rang = self.last_left is not None and self.last_left > 0 >= left
        self.last_left = left
        when = f"{self.event:%a %d %b %Y, %H:%M}"
        if left <= 0:
            ago = int(-left)
            return Display(big="It's time!", sub=f"{self.name} · {when}",
                           lines=[f"Started {words(ago)} ago" if ago >= 60 else "Starting now"],
                           tone="done", chime=rang)
        secs = math.ceil(left - 1e-9)
        d, h, m, s = split(secs)
        big = (f"{d}d {h:02d}:{m:02d}:{s:02d}" if d else f"{h:02d}:{m:02d}:{s:02d}")
        lines = [f"Nights to go: {(self.event.date() - t.local.date()).days:,}",
                 f"Working days in between: {working_days_between(t.local.date(), self.event.date(), self.weekend):,}"]
        return Display(big=big, sub=f"until {self.name} · {when}", lines=lines,
                       tone="warn" if secs <= 3600 else "normal")


def make_view(values: dict, now: datetime | None = None) -> CountdownView:
    now = now or datetime.now()
    weekend = values.get("weekend", WEEKEND_NAMES[0])
    if weekend not in WEEKENDS:
        fail("Choose which days are the weekend.")
    return CountdownView(check_name(values.get("name", "")), check_event(values.get("when", ""), now),
                         WEEKENDS[weekend])
