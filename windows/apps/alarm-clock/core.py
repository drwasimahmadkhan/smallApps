"""Alarm Clock core: alarms typed one per line, when each rings next, and a live alarm window with snooze.

    07:00 Weekdays Wake up          Monday to Friday
    09:00 Sat,Sun Weekend           chosen days (also Mon-Thu, or full day names)
    13:30 Daily Lunch               every day
    16:45 2026-12-20 Dentist        once, on that date (or 20-12-2026)
    06:15 Once Bus                  once, the next time it is 06:15 (no repeat word also means once)

The live window rings only while it is open (no tray icon, no background service, it does not wake a
sleeping PC). An alarm missed because the PC was asleep is listed as missed, not rung hours late. A ring
nobody answers stops by itself after 10 minutes. The alarm list and snooze length are saved in the user's
app data folder so they are back next time.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from smallapps_win.live import Display, LiveView, Tick, parse_date_time, parse_time_of_day
from smallapps_win.spec import InputError, Result, fail, number

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MAX_ALARMS = 50
MISSED_AFTER = timedelta(minutes=30)   # a ring found later than this (PC asleep) is reported, not rung
RING_FOR = 600                          # seconds an unanswered alarm keeps ringing
CHIME_EVERY = 4                         # seconds between chimes while ringing

_TIME = r"\d{1,2}(?:[:.]\d{2})?(?:\s*[ap]\.?m\.?)?"
_DAY = r"(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*"
_DAYLIST = rf"{_DAY}(?:\s*-\s*{_DAY})?(?:\s*[,/]\s*{_DAY}(?:\s*-\s*{_DAY})?)*"
_DATE = r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{4}"


@dataclass(frozen=True)
class Alarm:
    hour: int
    minute: int
    days: frozenset | None      # weekdays 0-6 for repeating alarms
    on: date | None             # a dated one-off
    label: str
    line: int

    @property
    def once(self) -> bool:
        return self.days is None

    def repeats(self) -> str:
        if self.on:
            return f"once on {self.on:%a %d %b %Y}"
        if self.days is None:
            return "once"
        if len(self.days) == 7:
            return "daily"
        if self.days == frozenset(range(5)):
            return "weekdays"
        if self.days == frozenset({5, 6}):
            return "weekends"
        return ", ".join(DAY_NAMES[d][:3] for d in sorted(self.days))

    def key(self) -> str:
        return f"{self.line}:{self.hour:02d}:{self.minute:02d}:{self.label}"


def _day(word: str, line: int) -> int:
    w = word.strip()[:3]
    if w not in DAYS or not DAY_NAMES[DAYS.index(w)].lower().startswith(word.strip()):
        fail(f"Alarm line {line}: \"{word}\" is not a day of the week.")
    return DAYS.index(w)


def parse_days(text: str, line: int) -> frozenset:
    days = set()
    for part in re.split(r"\s*[,/]\s*", text.strip()):
        if "-" in part:
            a, b = (_day(x, line) for x in part.split("-", 1))
            d = a
            while True:          # Fri-Mon wraps over the weekend
                days.add(d)
                if d == b:
                    break
                d = (d + 1) % 7
        else:
            days.add(_day(part, line))
    return frozenset(days)


def parse_alarms(text: str) -> list[Alarm]:
    alarms = []
    for n, raw in enumerate(str(text or "").splitlines(), 1):
        line = " ".join(raw.split())
        if not line or line.startswith("#"):
            continue
        low = line.lower()
        m = re.match(rf"({_TIME})(?:\s+|$)", low)
        if not m:
            fail(f"Alarm line {n}: start with the time, like 07:00 Weekdays Wake up.")
        h, mi = parse_time_of_day(m[1], f"Alarm line {n}")
        rest, rest_low = line[m.end():], low[m.end():]
        days, on = None, None
        if (d := re.match(rf"({_DATE})(?:\s+|$)", rest_low)):
            on = parse_date_time(d[1], f"Alarm line {n}", need_time=False).date()
        elif (d := re.match(r"(daily|every ?day|weekdays|weekends?|once)(?:\s+|$)", rest_low)):
            w = d[1].replace(" ", "")
            days = {"daily": frozenset(range(7)), "everyday": frozenset(range(7)),
                    "weekdays": frozenset(range(5)), "weekend": frozenset({5, 6}),
                    "weekends": frozenset({5, 6}), "once": None}[w]
        elif (d := re.match(rf"({_DAYLIST})(?:\s+|$)", rest_low)):
            days = parse_days(d[1], n)
        consumed = d.end() if d else 0
        label = rest[consumed:].strip()[:60] or "Alarm"
        alarms.append(Alarm(h, mi, days, on, label, n))
    if len(alarms) > MAX_ALARMS:
        fail(f"Use at most {MAX_ALARMS} alarms.")
    return alarms


def first_at_or_after(a: Alarm, after: datetime) -> datetime | None:
    """The first ring at or after `after` (None for a dated alarm that is past)."""
    if a.on:
        at = datetime(a.on.year, a.on.month, a.on.day, a.hour, a.minute)
        return at if at >= after else None
    day = after.date()
    for i in range(8):
        d = day + timedelta(days=i)
        at = datetime(d.year, d.month, d.day, a.hour, a.minute)
        if at >= after and (a.days is None or d.weekday() in a.days):
            return at
    return None


def rings(alarms: list[Alarm], after: datetime, count: int) -> list[tuple[datetime, Alarm]]:
    """The next `count` rings of all alarms from `after`, in time order. A one-off rings once."""
    out = []
    for a in alarms:
        at, k = first_at_or_after(a, after), 0
        while at is not None and k < count:
            out.append((at, a))
            k += 1
            if a.once:
                break
            at = first_at_or_after(a, at + timedelta(minutes=1))
    out.sort(key=lambda r: (r[0], r[1].line))
    return out[:count]


def span(delta: timedelta) -> str:
    mins = int(delta.total_seconds() // 60)
    d, rest = divmod(mins, 1440)
    h, m = divmod(rest, 60)
    if mins < 1:
        return "now"
    return " ".join(p for p in ((f"{d} d" if d else ""), (f"{h} h" if h else ""), (f"{m} min" if m else "")) if p)


def snooze_minutes(value) -> int:
    return int(number(value, "Snooze (minutes)", integer=True, minimum=1, maximum=60))


def schedule(text: str, now: datetime, count, snooze) -> Result:
    alarms = parse_alarms(text)
    if not alarms:
        fail("Type at least one alarm, like 07:00 Weekdays Wake up.")
    n = int(number(count, "Rings to list", integer=True, minimum=1, maximum=500))
    sz = snooze_minutes(snooze)
    rows = [[f"{at:%a %d %b %Y}", f"{at:%H:%M}", a.label, a.repeats(), span(at - now)]
            for at, a in rings(alarms, now, n)]
    past = [a for a in alarms if a.on and first_at_or_after(a, now) is None]
    items = [("Next alarm", f"{rows[0][2]} at {rows[0][1]} on {rows[0][0]} (in {rows[0][4]})" if rows else "none"),
             ("Alarms", f"{len(alarms)} ({len(alarms) - len(past)} still to ring)"),
             ("Snooze", f"{sz} min"),
             ("Rings listed", str(len(rows)))]
    note = " ".join(f"Line {a.line} ({a.label}, {a.on:%d %b %Y}) is in the past and will not ring." for a in past)
    return Result(items=items, columns=["Day", "Time", "Alarm", "Repeats", "In"], rows=rows,
                  note=(note + " " if note else "") + "Alarms ring only while the live window is open.")


class AlarmView(LiveView):
    title = "Alarm clock"
    buttons = (("apply", "Use these alarms"), ("snooze", "Snooze"), ("stop", "Stop alarm"),
               ("test", "Test sound"))
    tick_ms = 500
    big_font = 60
    text_box = True
    text_label = "Alarms, one per line (e.g. 07:00 Weekdays Wake up · 16:45 20-12-2026 Dentist):"
    state_file = "alarms.json"
    raise_on_chime = True

    def __init__(self, text: str, snooze: int):
        self.text, self.snooze = text, snooze
        self.draft = text
        self.alarms = parse_alarms(text)
        self.applied: datetime | None = None   # one-off alarms ring at their first time from here
        self.version = 0
        self.last_check: datetime | None = None
        self.ringing: list[tuple[datetime, Alarm]] = []
        self.ring_started: float | None = None
        self.last_chime: float | None = None
        self.snoozed: list[tuple[datetime, Alarm]] = []
        self.missed: list[str] = []
        self.test = False

    # ----- saving -----
    def state(self):
        return {"alarms": self.text, "snooze": self.snooze,
                "applied": self.applied.isoformat(timespec="seconds") if self.applied else None}

    def restore(self, data, from_form: bool) -> None:
        if from_form:
            return
        if isinstance(data, dict) and isinstance(data.get("alarms"), str):
            try:
                self.alarms = parse_alarms(data["alarms"])
                self.text = self.draft = data["alarms"]
                self.snooze = snooze_minutes(data.get("snooze", self.snooze))
                self.applied = datetime.fromisoformat(data["applied"]) if data.get("applied") else None
            except (ValueError, TypeError, InputError) as e:
                self.missed.append(f"Saved alarms could not be used ({e}).")
                self.text = self.draft = ""
                self.alarms = []
        else:  # first start: no example alarms ringing unasked
            self.text = self.draft = ""
            self.alarms = []
        self.version += 1

    # ----- buttons and typing -----
    def text_changed(self, text: str, t: Tick) -> None:
        self.draft = text

    def press(self, button: str, t: Tick) -> str | None:
        now = t.local
        if button == "apply":
            alarms = parse_alarms(self.draft)
            self.alarms, self.text, self.applied = alarms, self.draft, now
            self.ringing, self.snoozed = [], []
            self.last_check = now - timedelta(seconds=1)
            nxt = rings(alarms, now, 1)
            return (f"{len(alarms)} alarm(s) set. Next: {nxt[0][1].label} at {nxt[0][0]:%a %H:%M}." if nxt
                    else "No alarms set." if not alarms else "These alarms have no rings left.")
        if button == "test":
            self.test = True
            return "Playing the alarm sound (silent where Windows sounds are not available)."
        if not self.ringing:
            return None
        at, a = self.ringing.pop(0)
        self.ring_started = t.mono if self.ringing else None
        if button == "snooze":
            until = now + timedelta(minutes=self.snooze)
            self.snoozed.append((until, a))
            return f"{a.label}: snoozed until {until:%H:%M}."
        return f"{a.label}: stopped."

    # ----- ticking -----
    def _due(self, now: datetime) -> None:
        if self.applied is None:  # alarms just given (from the form): one-off alarms count from now
            self.applied = now.replace(microsecond=0)
        start = self.last_check if self.last_check is not None else now - timedelta(seconds=1)
        self.last_check = now
        if now <= start:          # the PC clock went back: nothing new is due
            return
        found = []
        for a in self.alarms:
            if a.once and not a.on:
                at = first_at_or_after(a, self.applied) if self.applied else None
                hits = [at] if at is not None and start < at <= now else []
            else:
                at, hits = first_at_or_after(a, start + timedelta(microseconds=1)), []
                while at is not None and at <= now:
                    hits.append(at)
                    if a.once:
                        break
                    at = first_at_or_after(a, at + timedelta(minutes=1))
            found += [(h, a) for h in hits]
        for until, a in list(self.snoozed):
            if start < until <= now:
                self.snoozed.remove((until, a))
                found.append((until, a))
        for at, a in sorted(found, key=lambda r: r[0]):
            if now - at > MISSED_AFTER:
                self.missed.append(f"Missed {at:%a %H:%M} {a.label} (the PC was asleep or the clock changed)")
            else:
                self.ringing.append((at, a))
        self.missed = self.missed[-5:]

    def render(self, t: Tick) -> Display:
        now = t.local
        self._due(now)
        chime = self.test
        self.test = False
        if self.ringing:
            if self.ring_started is None:
                self.ring_started = t.mono
            if t.mono - self.ring_started >= RING_FOR:   # nobody answered
                at, a = self.ringing.pop(0)
                self.missed.append(f"Not answered: {at:%a %H:%M} {a.label}")
                self.ring_started = t.mono if self.ringing else None
        lines = list(self.missed)
        if self.ringing:
            at, a = self.ringing[0]
            if self.last_chime is None or t.mono - self.last_chime >= CHIME_EVERY or t.mono < self.last_chime:
                chime, self.last_chime = True, t.mono
            more = f" (+{len(self.ringing) - 1} more)" if len(self.ringing) > 1 else ""
            return Display(big=f"{a.label[:24]}", sub=f"{at:%H:%M} alarm{more} · snooze {self.snooze} min",
                           lines=lines, tone="alert", chime=bool(chime), text=self.text,
                           text_id=self.version)
        self.last_chime = None
        upcoming = rings([a for a in self.alarms if not (a.once and not a.on)], now, 3)
        if self.applied:
            upcoming += [(at, a) for a in self.alarms if a.once and not a.on
                         for at in [first_at_or_after(a, self.applied)] if at is not None and at > now]
        upcoming += [(u, a) for u, a in self.snoozed if u > now]
        upcoming.sort(key=lambda r: r[0])
        lines += [f"{at:%a %d %b %H:%M}  {a.label}  (in {span(at - now)})" + (" · snoozed" if (at, a) in self.snoozed else "")
                  for at, a in upcoming[:4]]
        if not self.alarms:
            lines.append("No alarms yet: type them below and press Use these alarms.")
        return Display(big=f"{now:%H:%M:%S}", sub=f"{now:%A %d %B %Y}", lines=lines, chime=chime,
                       text=self.text, text_id=self.version, disabled={"snooze", "stop"})


def make_view(values: dict) -> AlarmView:
    return AlarmView(values.get("alarms", ""), snooze_minutes(values.get("snooze", "10")))
