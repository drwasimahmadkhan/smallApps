"""Reminder Popup core: reminders typed one per line, when each one pops up, and a live window that comes to
the front, chimes and shows the message until you press Done (or Snooze).

    in 20 min Check the oven                       once, 20 minutes after you set it (also: in 1h30m, in 2 hours)
    at 14:30 Call the bank                          once, the next time it is 14:30 (also: 2:30 pm)
    20-12-2026 10:00 Pay the electricity bill       once, on that date (also 2026-12-20 10:00)
    every 45 min Drink water                        again and again, counted from when you set it
    every 2 h from 09:00 to 17:00 Walk for 5 min    each day at 09:00, 11:00, 13:00, 15:00 and 17:00
    daily 21:00 Plan tomorrow                       every day at that time

Reminders pop up only while the window is open (no tray icon, no background service, it does not wake a
sleeping PC). A reminder found more than 30 minutes late (the PC was asleep) is listed as missed instead of
popping up hours later. A popped-up reminder chimes three times and then stays on screen, quietly, until Done.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import islice

from smallapps_win.live import Display, LiveView, Tick, parse_date_time, parse_time_of_day
from smallapps_win.spec import InputError, Result, fail, number

MAX_REMINDERS = 50
MAX_MESSAGE = 200
MISSED_AFTER = timedelta(minutes=30)
CATCH_UP = timedelta(days=7)         # after a long close, only this much is checked for missed reminders
CHIMES = (0, 15, 30)          # seconds after popping up at which it chimes; then it stays quietly
ONCE, EVERY, WINDOW, DAILY, DATED = "once", "every", "window", "daily", "dated"

_TIME = r"\d{1,2}(?:[:.]\d{2})?(?:\s*[ap]\.?m\.?)?"
_DATE = r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{4}"
_UNITS = {"m": 60, "min": 60, "mins": 60, "minute": 60, "minutes": 60,
          "h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600, "d": 86400, "day": 86400, "days": 86400}


@dataclass(frozen=True)
class Reminder:
    kind: str
    message: str
    line: int
    delay: int = 0                 # seconds, for "in ..." and "every ..."
    hour: int = 0
    minute: int = 0
    at: datetime | None = None     # dated reminders
    until: tuple[int, int] | None = None   # "every ... from A to B": the end of the daily window

    def repeats(self) -> str:
        if self.kind == EVERY:
            return f"every {span_text(self.delay)}"
        if self.kind == WINDOW:
            return (f"every {span_text(self.delay)}, {self.hour:02d}:{self.minute:02d} to "
                    f"{self.until[0]:02d}:{self.until[1]:02d} daily")
        if self.kind == DAILY:
            return "daily"
        return "once"


def span_text(secs: float) -> str:
    mins = int(round(secs / 60))
    d, rest = divmod(mins, 1440)
    h, m = divmod(rest, 60)
    parts = [f"{d} d" if d else "", f"{h} h" if h else "", f"{m} min" if m else ""]
    return " ".join(p for p in parts if p) or "0 min"


def parse_span(text: str, label: str) -> int:
    """'20 min', '20m', '1h30m', '1 h 30 min', '2 hours', '1:30' (h:mm), '45' (minutes) -> seconds."""
    t = " ".join(str(text or "").lower().split())
    m = re.fullmatch(r"(\d{1,3}):([0-5]\d)", t)
    if m:
        return int(m[1]) * 3600 + int(m[2]) * 60
    if re.fullmatch(r"\d{1,5}", t):
        return int(t) * 60
    parts = re.findall(r"(\d{1,5}(?:\.\d+)?)\s*([a-z]+)", t)
    if not parts or re.sub(r"(\d{1,5}(?:\.\d+)?)\s*([a-z]+)", "", t).strip():
        fail(f"{label}: \"{text}\" is not a length of time. Write it like 20 min, 1h30m or 2 hours.")
    total = 0.0
    for n, unit in parts:
        if unit not in _UNITS:
            fail(f"{label}: \"{unit}\" is not minutes or hours. Write it like 20 min or 2 h.")
        total += float(n) * _UNITS[unit]
    return int(round(total))


def _split_span(rest: str) -> tuple[str, str]:
    """The length of time at the start of `rest`, and the message after it."""
    m = re.match(r"(\d{1,3}:[0-5]\d|(?:\d{1,5}(?:\.\d+)?\s*(?:minutes|minute|mins|min|hours|hour|hrs|hr|days|day|m|h|d)"
                 r"(?![a-z])\s*)+)", rest, re.I)
    if not m:
        return "", rest
    return m[1].strip(), rest[m.end():].strip()


def message(text: str, line: int) -> str:
    t = " ".join(text.split())
    if len(t) > MAX_MESSAGE:
        fail(f"Reminder line {line}: the message is too long (at most {MAX_MESSAGE} characters).")
    return t or "Reminder"


def parse_reminders(text: str) -> list[Reminder]:
    out = []
    for n, raw in enumerate(str(text or "").splitlines(), 1):
        line = " ".join(raw.split())
        if not line or line.startswith("#"):
            continue
        low = line.lower()
        label = f"Reminder line {n}"
        if low.startswith("in "):
            span, rest = _split_span(line[3:])
            if not span:
                fail(f"{label}: after \"in\" write how long in minutes, hours or days, like in 20 min Check the oven.")
            secs = parse_span(span, label)
            if not 60 <= secs <= 30 * 86400:
                fail(f"{label}: \"in\" must be 1 minute to 30 days.")
            out.append(Reminder(ONCE, message(rest, n), n, delay=secs))
        elif low.startswith("every "):
            span, rest = _split_span(line[6:])
            if not span:
                fail(f"{label}: after \"every\" write how often in minutes, hours or days, like every 45 min Drink water.")
            secs = parse_span(span, label)
            if not 60 <= secs <= 86400:
                fail(f"{label}: \"every\" must be 1 minute to 24 hours.")
            w = re.match(rf"from\s+({_TIME})\s+to\s+({_TIME})(?:\s+|$)", rest, re.I)
            if w:
                (h1, m1), (h2, m2) = parse_time_of_day(w[1], label), parse_time_of_day(w[2], label)
                if h2 * 60 + m2 <= h1 * 60 + m1:
                    fail(f"{label}: the \"to\" time must be later in the same day than the \"from\" time.")
                out.append(Reminder(WINDOW, message(rest[w.end():], n), n, delay=secs, hour=h1, minute=m1,
                                    until=(h2, m2)))
            elif re.match(r"from\b", rest, re.I):
                fail(f"{label}: write the times like every 2 h from 09:00 to 17:00 Walk.")
            else:
                out.append(Reminder(EVERY, message(rest, n), n, delay=secs))
        elif (m := re.match(rf"(?:daily|every ?day)\s+(?:at\s+)?({_TIME})(?:\s+|$)", low)):
            h, mi = parse_time_of_day(m[1], label)
            out.append(Reminder(DAILY, message(line[m.end():], n), n, hour=h, minute=mi))
        elif (m := re.match(rf"({_DATE})\s+(?:at\s+)?({_TIME})(?:\s+|$)", low)):
            at = parse_date_time(f"{m[1]} {m[2]}", label)
            out.append(Reminder(DATED, message(line[m.end():], n), n, at=at))
        elif (m := re.match(rf"(?:at\s+)?({_TIME})(?:\s+|$)", low)) and (low.startswith("at ")
                                                                          or re.search(r"[:.ap]", m[1])):
            h, mi = parse_time_of_day(m[1], label)
            out.append(Reminder(ONCE, message(line[m.end():], n), n, hour=h, minute=mi, delay=-1))
        else:
            fail(f"{label}: start with when, like: in 20 min ..., at 14:30 ..., every 45 min ..., "
                 "daily 21:00 ... or 20-12-2026 10:00 ...")
    if len(out) > MAX_REMINDERS:
        fail(f"Use at most {MAX_REMINDERS} reminders.")
    return out


def rings_after(r: Reminder, after: datetime, applied: datetime):
    """Ring times later than `after`, in order. `applied` is when the reminders were set: "in" and "every"
    count from it, and a time of day means the first such time at or after it."""
    if r.kind == ONCE:
        if r.delay >= 0:
            at = applied + timedelta(seconds=r.delay)
        else:
            at = applied.replace(hour=r.hour, minute=r.minute, second=0, microsecond=0)
            if at < applied.replace(microsecond=0):
                at += timedelta(days=1)
        if at > after:
            yield at
        return
    if r.kind == DATED:
        if r.at > after:
            yield r.at
        return
    if r.kind == EVERY:
        k = max(1, int((after - applied).total_seconds() // r.delay) + 1)
        while True:
            yield applied + timedelta(seconds=r.delay * k)
            k += 1
    day = after.date()
    while True:
        base = datetime(day.year, day.month, day.day, r.hour, r.minute)
        if r.kind == DAILY:
            times = [base]
        else:
            end = datetime(day.year, day.month, day.day, *r.until)
            times, t = [], base
            while t <= end:
                times.append(t)
                t += timedelta(seconds=r.delay)
        for t in times:
            if t > after:
                yield t
        day += timedelta(days=1)


def due(reminders: list[Reminder], start: datetime, end: datetime, applied: datetime) -> list[tuple[datetime, Reminder]]:
    """Every ring in (start, end], in time order."""
    out = []
    for r in reminders:
        for at in rings_after(r, start, applied):
            if at > end:
                break
            out.append((at, r))
    return sorted(out, key=lambda x: (x[0], x[1].line))


def next_rings(reminders: list[Reminder], after: datetime, applied: datetime, n: int) -> list[tuple[datetime, Reminder]]:
    """The next n rings of all reminders after `after`, in time order."""
    out = [(at, r) for r in reminders for at in islice(rings_after(r, after, applied), n)]
    return sorted(out, key=lambda x: (x[0], x[1].line))[:n]


def until_text(secs: float) -> str:
    """Time left, rounded up to the minute ('1 min' for 20 seconds)."""
    return span_text(math.ceil(max(0.0, secs) / 60 - 1e-9) * 60)


def snooze_minutes(value) -> int:
    return int(number(value, "Snooze (minutes)", integer=True, minimum=1, maximum=120))


def schedule(text: str, now: datetime, hours, snooze) -> Result:
    reminders = parse_reminders(text)
    if not reminders:
        fail("Type at least one reminder, like: in 20 min Check the oven.")
    h = number(hours, "Hours to look ahead", minimum=1, maximum=24 * 31)
    sz = snooze_minutes(snooze)
    rows = [[f"{at:%a %d %b %Y}", f"{at:%H:%M}", r.message, r.repeats(), "in " + until_text((at - now).total_seconds()) if at > now else "now"]
            for at, r in due(reminders, now - timedelta(microseconds=1), now + timedelta(hours=h, microseconds=-1), now)]
    past = [r for r in reminders if r.kind == DATED and r.at < now]
    shown = rows[:500]
    items = [("Next reminder", f"{shown[0][2]} at {shown[0][1]} on {shown[0][0]} ({shown[0][4]})" if shown else "none"),
             ("Reminders", f"{len(reminders)} ({len(reminders) - len(past)} still to pop up)"),
             ("Pop-ups in the next " + span_text(h * 3600), str(len(rows))),
             ("Snooze", f"{sz} min")]
    note = " ".join(f"Line {r.line} ({r.message}, {r.at:%d %b %Y %H:%M}) is in the past." for r in past)
    if len(rows) > 500:
        note += f" Only the first 500 of {len(rows)} pop-ups are listed."
    note += " \"In\" and \"every\" reminders count from when you press Use these reminders in the live window."
    return Result(items=items, columns=["Day", "Time", "Reminder", "Repeats", "When"], rows=shown, note=note.strip())


class ReminderView(LiveView):
    title = "Reminders"
    buttons = (("apply", "Use these reminders"), ("done", "Done"), ("snooze", "Snooze"), ("test", "Test sound"))
    tick_ms = 500
    big_font = 36
    text_box = True
    text_label = "Reminders, one per line (in 20 min Tea · at 14:30 Call bank · every 45 min Water · daily 21:00 Plan):"
    state_file = "reminders.json"
    raise_on_chime = True

    def __init__(self, text: str, snooze: int):
        self.text = self.draft = text
        self.snooze = snooze
        self.reminders = parse_reminders(text)
        self.applied: datetime | None = None
        self.version = 0
        self.last_check: datetime | None = None
        self.popped: list[tuple[datetime, Reminder]] = []
        self.pop_mono: float | None = None
        self.snoozed: list[tuple[datetime, Reminder]] = []
        self.missed: list[str] = []
        self.test = False
        self._last_age: float | None = None

    def state(self):
        return {"reminders": self.text, "snooze": self.snooze,
                "applied": self.applied.isoformat(timespec="seconds") if self.applied else None,
                "checked": self.last_check.isoformat(timespec="seconds") if self.last_check else None}

    def restore(self, data, from_form: bool) -> None:
        if from_form:
            return
        if isinstance(data, dict) and isinstance(data.get("reminders"), str):
            try:
                self.reminders = parse_reminders(data["reminders"])
                self.text = self.draft = data["reminders"]
                self.snooze = snooze_minutes(data.get("snooze", self.snooze))
                self.applied = datetime.fromisoformat(data["applied"]) if data.get("applied") else None
                self.last_check = datetime.fromisoformat(data["checked"]) if data.get("checked") else None
            except (ValueError, TypeError, InputError) as e:
                self.missed.append(f"Saved reminders could not be used ({e}).")
                self.text = self.draft = ""
                self.reminders, self.applied, self.last_check = [], None, None
        else:      # the first start: no example reminders popping up unasked
            self.text = self.draft = ""
            self.reminders = []
        self.version += 1

    def text_changed(self, text: str, t: Tick) -> None:
        self.draft = text

    def press(self, button: str, t: Tick) -> str | None:
        now = t.local
        if button == "apply":
            reminders = parse_reminders(self.draft)
            self.reminders, self.text, self.applied = reminders, self.draft, now
            self.popped, self.snoozed, self.pop_mono = [], [], None
            self.last_check = now - timedelta(seconds=1)
            nxt = next_rings(reminders, now - timedelta(seconds=1), now, 1)
            return (f"{len(reminders)} reminder(s) set. Next: {nxt[0][1].message} at {nxt[0][0]:%a %H:%M}." if nxt
                    else "No reminders set." if not reminders else "These reminders have nothing left to pop up.")
        if button == "test":
            self.test = True
            return "Playing the reminder sound (silent where Windows sounds are not available)."
        if not self.popped:
            return None
        at, r = self.popped.pop(0)
        self.pop_mono = t.mono if self.popped else None
        self._last_age = None                 # the next one waiting chimes when it shows
        if button == "snooze":
            until = now + timedelta(minutes=self.snooze)
            self.snoozed.append((until, r))
            return f"{r.message}: again at {until:%H:%M}."
        return f"{r.message}: done."

    def _check(self, now: datetime) -> list[tuple[datetime, Reminder]]:
        if self.applied is None:              # reminders given from the form count from now
            self.applied = now.replace(microsecond=0)
        start = self.last_check if self.last_check is not None else now - timedelta(seconds=1)
        self.last_check = now
        if now <= start:                      # the PC clock went back: nothing new is due
            return []
        if now - start > CATCH_UP:             # closed for weeks: only the last week is looked at
            start = now - CATCH_UP
            self.missed.append(f"This window was closed for more than {CATCH_UP.days} days; older reminders "
                               "were not checked.")
        found = due(self.reminders, start, now, self.applied)
        for until, r in list(self.snoozed):
            if start < until <= now:
                self.snoozed.remove((until, r))
                found.append((until, r))
        new, lost, last = [], Counter(), {}
        for at, r in sorted(found, key=lambda x: x[0]):
            if now - at > MISSED_AFTER:
                lost[r.line] += 1
                last[r.line] = (at, r)
            else:
                new.append((at, r))
        for line, count in lost.items():
            at, r = last[line]
            self.missed.append(f"Missed: {r.message[:50]}" + (f" x{count}" if count > 1 else "") +
                               f" (last due {at:%a %d %b %H:%M}; the PC was asleep or this window was closed)")
        self.missed = self.missed[-5:]
        return new

    def render(self, t: Tick) -> Display:
        now = t.local
        new = self._check(now)
        if new and not self.popped:
            self.pop_mono = t.mono
        self.popped += new
        chime, self.test = self.test, False
        lines = list(self.missed)
        if self.popped:
            if self.pop_mono is None or t.mono < self.pop_mono:
                self.pop_mono = t.mono
            age = t.mono - self.pop_mono
            last_age = self._last_age
            if new or any((last_age is None or last_age < c) and age >= c for c in CHIMES):
                chime = True
            self._last_age = age
            at, r = self.popped[0]
            more = f"  (+{len(self.popped) - 1} more waiting)" if len(self.popped) > 1 else ""
            short = r.message if len(r.message) <= 28 else r.message[:27] + "…"
            return Display(big=short, sub=f"{r.message}  ·  {at:%H:%M}{more}", lines=lines, tone="alert",
                           chime=chime, text=self.text, text_id=self.version, disabled={"apply"})
        self._last_age = None
        upcoming = next_rings(self.reminders, now, self.applied, 4) if self.reminders else []
        upcoming = sorted(upcoming + [(u, r) for u, r in self.snoozed if u > now], key=lambda x: x[0])[:4]
        lines += [f"{at:%a %H:%M}  {r.message[:50]}  (in {until_text((at - now).total_seconds())})"
                  for at, r in upcoming]
        if not self.reminders:
            lines.append("No reminders yet: type them below and press Use these reminders.")
        sub = f"Next: {upcoming[0][1].message[:60]} at {upcoming[0][0]:%H:%M}" if upcoming else "Nothing to remind"
        return Display(big=f"{now:%H:%M}", sub=sub, lines=lines, chime=chime, text=self.text, text_id=self.version,
                       disabled={"done", "snooze"})


def make_view(values: dict) -> ReminderView:
    return ReminderView(values.get("reminders", ""), snooze_minutes(values.get("snooze", "5")))
