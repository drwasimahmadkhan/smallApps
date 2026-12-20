"""Cron Helper core: read a standard 5-field cron line, explain it in words and list its next run times,
or build a line from plain choices.

Rules follow Vixie cron / cronie (the cron of Linux servers), which GitHub Actions and most hosts copy:
minute hour day-of-month month day-of-week; '*', lists '1,15', ranges '1-5', steps '*/15' and '10-50/20',
month and weekday names (JAN, MON), 0 or 7 for Sunday, and the shortcuts @hourly, @daily, @weekly,
@monthly, @yearly. When BOTH day fields are restricted (neither starts with '*'), a day runs when EITHER
matches, exactly as cron does: '0 9 1 * MON' is the 1st of the month AND every Monday.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from smallapps_win.spec import fail, number

FIELDS = [  # name, low, high
    ("minute", 0, 59), ("hour", 0, 23), ("day of month", 1, 31), ("month", 1, 12), ("day of week", 0, 7)]
MONTH_NAMES = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DAY_NAMES = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
MONTH_WORDS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December"]
DAY_WORDS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
MACROS = {"@yearly": "0 0 1 1 *", "@annually": "0 0 1 1 *", "@monthly": "0 0 1 * *", "@weekly": "0 0 * * 0",
          "@daily": "0 0 * * *", "@midnight": "0 0 * * *", "@hourly": "0 * * * *"}
SEARCH_YEARS = 28  # the calendar repeats every 28 years, so a line that never runs in 28 years never runs
MAX_RUNS = 100

_NAME = "(?:" + "|".join(MONTH_NAMES + DAY_NAMES) + ")"
_TIME_TOKEN = re.compile(r"[0-9*?/,\-LW#]+|" + _NAME + r"(?:[-,]" + _NAME + ")*", re.IGNORECASE)

FREQS = ["Every N minutes", "Every N hours", "Daily", "Weekly", "Monthly", "Yearly"]


# ---------- reading a line ----------

def _value(tok: str, idx: int, field: str) -> int:
    name, lo, hi = FIELDS[idx]
    t = tok.upper()
    names = MONTH_NAMES if idx == 3 else DAY_NAMES if idx == 4 else None
    if names and t in names:
        return names.index(t) + (1 if idx == 3 else 0)
    if not re.fullmatch(r"\d{1,2}", tok):
        hint = ""
        if t in ("?", "L", "W") or "#" in t or t.endswith(("L", "W")):
            hint = " ?, L, W and # are Quartz/Jenkins extras, not standard cron."
        elif names:
            hint = f" Use a number {lo}-{hi} or a name like {names[0]}."
        fail(f'"{tok}" in the {name} field ("{field}") is not a valid value.{hint}')
    n = int(tok)
    if not lo <= n <= hi:
        fail(f"{n} is outside the {name} range {lo}-{hi} (in \"{field}\").")
    return n


def parse_field(field: str, idx: int) -> set[int]:
    name, lo, hi = FIELDS[idx]
    out: set[int] = set()
    for part in field.split(","):
        if not part:
            fail(f'The {name} field "{field}" has an empty item (two commas or a comma at the end).')
        rng, _, step_s = part.partition("/")
        if _:
            if not re.fullmatch(r"\d{1,4}", step_s):
                fail(f'The step "/{step_s}" in the {name} field must be a whole number.')
            step = int(step_s)
            if step < 1:
                fail(f"A step of 0 in the {name} field never moves on. Use /1 or more.")
        else:
            step = 1
        if rng == "*":
            a, b = lo, hi
            if idx == 4:
                b = 6  # * in day of week is Sunday..Saturday once
        elif "-" in rng:
            x, _, y = rng.partition("-")
            a, b = _value(x, idx, field), _value(y, idx, field)
            if idx == 4 and b == 0 and a > 0:
                b = 7  # FRI-SUN
            if a > b:
                fail(f'The range "{rng}" in the {name} field goes backwards. Write the smaller value first.')
        else:
            a = _value(rng, idx, field)
            b = hi if _ else a  # "5/10" means 5-max/10, as cron reads it
            if _ and idx == 4:
                b = 6
        out.update(range(a, b + 1, step))
    if idx == 4 and 7 in out:  # 7 is Sunday too
        out.discard(7)
        out.add(0)
    return out


class Cron:
    def __init__(self, line: str):
        text = " ".join(str(line or "").split())
        if not text:
            fail("Type a cron line, for example: */15 9-17 * * 1-5")
        self.reboot = False
        self.source = text
        if text.startswith("@"):
            m, _, self.command = text.partition(" ")
            m = m.lower()
            if m == "@reboot":
                self.reboot = True
                parts = "* * * * *".split(" ")
            elif m in MACROS:
                parts = MACROS[m].split(" ")
            else:
                fail(f"{m} is not a cron shortcut. Known: @hourly, @daily, @weekly, @monthly, @yearly, @reboot.")
        else:
            parts = text.split(" ")
            if len(parts) < 5:
                fail(f"A cron line has 5 time fields (minute hour day month weekday); this one has {len(parts)}.")
            if len(parts) in (6, 7) and all(_TIME_TOKEN.fullmatch(p) for p in parts):
                # "0 30 9 * * MON" (seconds first) is Quartz/Spring format: refuse it rather than misread it
                fail("This looks like a 6- or 7-field Quartz/Spring line (seconds first). Standard cron has 5 "
                     "fields: minute hour day month weekday. Drop the seconds (and year) field.")
            self.command = " ".join(parts[5:])
            parts = parts[:5]
        self.fields_text = parts
        self.sets = [parse_field(f, i) for i, f in enumerate(parts)]
        self.dom_star = parts[2].startswith("*")
        self.dow_star = parts[4].startswith("*")
        self.minutes = sorted(self.sets[0])
        self.hours = sorted(self.sets[1])

    @property
    def line(self) -> str:
        return " ".join(self.fields_text)

    def day_matches(self, d: date) -> bool:
        if d.month not in self.sets[3]:
            return False
        dom = d.day in self.sets[2]
        dow = (d.isoweekday() % 7) in self.sets[4]
        if self.dom_star or self.dow_star:
            return dom and dow
        return dom or dow

    def next_runs(self, start: datetime, count: int) -> list[datetime]:
        """The next `count` run times strictly after `start` (to the minute)."""
        if self.reboot:
            return []
        start = start.replace(second=0, microsecond=0)
        out: list[datetime] = []
        d = start.date()
        end = date(min(start.year + SEARCH_YEARS, 9999), 12, 31)
        while d <= end and len(out) < count:
            if self.day_matches(d):
                for h in self.hours:
                    for m in self.minutes:
                        t = datetime(d.year, d.month, d.day, h, m)
                        if t > start:
                            out.append(t)
                            if len(out) == count:
                                return out
            if d == date(9999, 12, 31):
                break
            d += timedelta(days=1)
        return out


# ---------- words ----------

def _join(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _runs(values: list[int]) -> list[tuple[int, int]]:
    out: list[list[int]] = []
    for v in values:
        if out and v == out[-1][1] + 1:
            out[-1][1] = v
        else:
            out.append([v, v])
    return [(a, b) for a, b in out]


def _step(values: list[int], lo: int, hi: int) -> int | None:
    """15 when values are lo, lo+15, ... up to hi (a */15 pattern)."""
    if len(values) < 3 or values[0] != lo:
        return None
    s = values[1] - values[0]
    if all(b - a == s for a, b in zip(values, values[1:])) and values[-1] + s > hi:
        return s
    return None


def _list_words(values: list[int], fmt) -> str:
    parts = []
    for a, b in _runs(values):
        if b - a >= 2:
            parts.append(f"{fmt(a)} to {fmt(b)}")
        elif b == a + 1:
            parts += [fmt(a), fmt(b)]
        else:
            parts.append(fmt(a))
    return _join(parts)


def field_words(c: Cron, idx: int) -> str:
    vals = sorted(c.sets[idx])
    name, lo, hi = FIELDS[idx]
    if idx == 4:
        hi = 6
    full = len(vals) == hi - lo + 1
    if idx == 0:
        if full:
            return "every minute"
        s = _step(vals, 0, 59)
        if s:
            return f"every {s} minutes (at minute {_join([str(v) for v in vals])})" if 60 % s else f"every {s} minutes"
        return "at minute " + _list_words(vals, str)
    if idx == 1:
        if full:
            return "every hour"
        s = _step(vals, 0, 23)
        if s:
            return f"every {s} hours"
        return "in hour " + _list_words(vals, lambda h: f"{h:02d}")
    if idx == 2:
        return "every day of the month" if full else "on day " + _list_words(vals, str) + " of the month"
    if idx == 3:
        return "every month" if full else "in " + _list_words(vals, lambda m: MONTH_WORDS[m - 1])
    return "every day of the week" if full else "on " + _list_words(vals, lambda d: DAY_WORDS[d])


def hour_words(hours: list[int]) -> str:
    runs = _runs(hours)
    if len(runs) == 1:
        a, b = runs[0]
        return f"between {a:02d}:00 and {b:02d}:59"
    return "in hours " + _list_words(hours, lambda h: f"{h:02d}")


def explain(c: Cron) -> str:
    if c.reboot:
        return "Once, each time the computer (cron service) starts."
    mins, hours = c.minutes, c.hours
    if len(mins) * len(hours) <= 12:
        when = "At " + _join([f"{h:02d}:{m:02d}" for h in hours for m in mins])
    else:
        mw = field_words(c, 0)
        when = mw[0].upper() + mw[1:]
        if len(hours) != 24:
            when += ", " + hour_words(hours)
    days = []
    dom_full = len(c.sets[2]) == 31
    dow_full = len(c.sets[4]) == 7
    if not dom_full and not dow_full and not c.dom_star and not c.dow_star:
        days.append(field_words(c, 2) + " or " + field_words(c, 4))
    else:
        if not dom_full:
            days.append(field_words(c, 2))
        if not dow_full:
            days.append(field_words(c, 4))
    if not days:
        days.append("every day")
    if len(c.sets[3]) != 12:
        days.append(field_words(c, 3))
    return when + ", " + ", ".join(days) + "."


# ---------- building ----------

def _hhmm(value) -> tuple[int, int]:
    t = str(value or "").strip().lower().replace(".", ":")
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", t)
    if not m:
        fail(f'Time "{value}" is not a time. Write it like 09:30, 21:00 or 9:30 pm.')
    h, mi = int(m[1]), int(m[2] or 0)
    if m[3]:
        if not 1 <= h <= 12:
            fail(f'Time "{value}": with am/pm the hour must be 1 to 12.')
        h = h % 12 + (12 if m[3] == "pm" else 0)
    if h > 23 or mi > 59:
        fail(f'Time "{value}" is not a real time of day (00:00 to 23:59).')
    return h, mi


def _weekdays(value) -> str:
    t = str(value or "").strip()
    if not t:
        fail("Type the days of the week, for example Mon, Wed, Fri or Mon-Fri.")
    days: set[int] = set()
    for part in re.split(r"[,\s]+", t):
        if not part:
            continue
        a, _, b = part.partition("-")
        def one(x: str) -> int:
            x3 = x.strip()[:3].upper()
            if x3 in DAY_NAMES and DAY_WORDS[DAY_NAMES.index(x3)].upper().startswith(x.strip().upper()):
                return DAY_NAMES.index(x3)
            fail(f'"{x}" is not a day of the week. Use names like Mon, Tue or Monday.')
        x, y = one(a), one(b) if b else None
        if y is None:
            days.add(x)
        else:
            if y < x:
                fail(f'The day range "{part}" goes backwards; Sunday comes first in cron, so write Sat, Sun instead of Sat-Sun.')
            days.update(range(x, y + 1))
    vals = sorted(days)
    return ",".join(f"{a}-{b}" if b - a >= 2 else (f"{a},{b}" if b > a else str(a)) for a, b in _runs(vals))


def build(freq: str, every_n, at_time, weekdays, day_of_month, month) -> tuple[str, str]:
    """(cron line, warning) from plain choices."""
    warn = ""
    if freq == "Every N minutes":
        n = int(number(every_n, "Every N", integer=True, minimum=1, maximum=59))
        line = "* * * * *" if n == 1 else f"*/{n} * * * *"
        if 60 % n:
            last = (59 // n) * n
            warn = (f"{n} does not divide 60, so the count restarts each hour: runs at :{last:02d} and then :00, "
                    f"only {60 - last} minutes apart.")
        return line, warn
    if freq == "Every N hours":
        n = int(number(every_n, "Every N", integer=True, minimum=1, maximum=23))
        h, m = _hhmm(at_time) if str(at_time or "").strip() else (0, 0)
        line = f"{m} * * * *" if n == 1 else f"{m} {h % n}-23/{n} * * *" if h % n else f"{m} */{n} * * *"
        if 24 % n:
            warn = f"{n} does not divide 24, so the count restarts at midnight and the gap over midnight is shorter."
        return line, warn
    h, m = _hhmm(at_time)
    if freq == "Daily":
        return f"{m} {h} * * *", ""
    if freq == "Weekly":
        return f"{m} {h} * * {_weekdays(weekdays)}", ""
    dom = int(number(day_of_month, "Day of month", integer=True, minimum=1, maximum=31))
    if freq == "Monthly":
        if dom > 28:
            warn = (f"Months without a day {dom} are skipped (cron has no 'last day of month'). "
                    "Use 28 or less to run every month.")
        return f"{m} {h} {dom} * *", warn
    if freq == "Yearly":
        mo = str(month or "").strip()
        k = mo[:3].upper()
        if k in MONTH_NAMES and MONTH_WORDS[MONTH_NAMES.index(k)].upper().startswith(mo.upper()):
            mon = MONTH_NAMES.index(k) + 1
        else:
            mon = int(number(mo, "Month", integer=True, minimum=1, maximum=12))
        if dom > [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mon - 1]:
            fail(f"{MONTH_WORDS[mon - 1]} has no day {dom}.")
        if mon == 2 and dom == 29:
            warn = "29 February only comes in leap years, so this runs once every 4 years."
        return f"{m} {h} {dom} {mon} *", warn
    fail("Choose how often it should run.")


def parse_start(value, now: datetime) -> datetime:
    t = " ".join(str(value or "").split())
    if not t:
        return now
    for f in ("%Y-%m-%d %H:%M", "%d-%m-%Y %H:%M", "%d/%m/%Y %H:%M", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            d = datetime.strptime(t, f)
        except ValueError:
            continue
        if not 1970 <= d.year <= 2200:
            fail(f"Start {t} is outside the years 1970 to 2200.")
        return d
    fail(f'Start "{t}" is not a date and time. Write it like 2026-12-17 09:00 or 17-12-2026 09:00.')
