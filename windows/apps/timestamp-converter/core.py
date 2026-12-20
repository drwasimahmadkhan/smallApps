"""Timestamp Converter core: Unix epoch numbers (seconds, milliseconds, microseconds, nanoseconds) to dates and
dates back to epoch numbers, in UTC and in a chosen UTC offset, plus Excel serial dates and Windows FILETIME.

Every moment is kept as a whole number of nanoseconds since 1970-01-01 00:00:00 UTC, so no float rounding
creeps in (1700000000.123 stays .123, not .12299990654)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from email.utils import parsedate_tz

from smallapps_win.spec import InputError, fail

UNITS = ["Auto", "Seconds", "Milliseconds", "Microseconds", "Nanoseconds"]
SCALE = {"Seconds": 10 ** 9, "Milliseconds": 10 ** 6, "Microseconds": 10 ** 3, "Nanoseconds": 1}
ORDERS = ["Day first (17/12/2026)", "Month first (12/17/2026)"]
NS = 10 ** 9
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
MIN_NS = -62135596800 * NS            # 0001-01-01 00:00:00 UTC
MAX_NS = (253402300800 * NS) - 1      # 9999-12-31 23:59:59.999999999 UTC
EXCEL_EPOCH = datetime(1899, 12, 30)  # Excel's day 0 (its serial 60 is the 29 Feb 1900 that never was)
FILETIME_EPOCH_S = 11644473600        # seconds from 1601-01-01 to 1970-01-01
MAX_LINES = 5000
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                      "dec"], 1)}


# ---------- time zones (fixed offsets) ----------

def parse_zone(text: str, local_offset=None) -> tuple[str, int | None]:
    """'+05:00', '+5', 'UTC+5:30', '-0400', 'UTC' or 'Z' -> (label, offset in minutes). 'local' -> ('local',
    None): the offset of this computer's zone is then worked out for each moment (it may change for summer time)."""
    t = (text or "").strip().upper().replace(" ", "")
    if t in ("LOCAL", "THISCOMPUTER", "PC"):
        return "this computer's zone", None
    if t in ("", "UTC", "Z", "GMT", "UTC+0", "GMT+0", "+0", "+00:00"):
        return "UTC", 0
    m = re.fullmatch(r"(?:UTC|GMT)?([+-])(\d{1,2})(?::?(\d{2}))?", t)
    if not m:
        fail("Type the time zone as an offset from UTC, like +05:00 for Pakistan, -04:00, UTC, or local.")
    sign = 1 if m.group(1) == "+" else -1
    h, mi = int(m.group(2)), int(m.group(3) or 0)
    if mi >= 60 or h * 60 + mi > 14 * 60 or (sign < 0 and h * 60 + mi > 12 * 60):
        fail("Time zone offsets run from -12:00 to +14:00.")
    minutes = sign * (h * 60 + mi)
    return fmt_offset(minutes), minutes


def fmt_offset(minutes: int) -> str:
    sign = "+" if minutes >= 0 else "-"
    return f"{sign}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"


def offset_at(ns: int, zone_minutes: int | None) -> int:
    """Minutes ahead of UTC at this moment: the fixed offset, or this computer's zone."""
    if zone_minutes is not None:
        return zone_minutes
    try:
        dt = (EPOCH + timedelta(microseconds=ns // 1000)).astimezone()
        return int(dt.utcoffset().total_seconds() // 60)
    except (OverflowError, OSError, ValueError):
        fail("This computer cannot show its own time zone for that date. Type an offset like +05:00 instead.")


# ---------- reading input ----------

def check_range(ns: int) -> int:
    if not MIN_NS <= ns <= MAX_NS:
        fail("That is outside the years 1 to 9999, which dates can show.")
    return ns


def guess_unit(number: Decimal) -> str:
    """Seconds unless the number is too big to be seconds of a sensible date (the usual rule of thumb):
    up to 11 digits (before the year 5138) are seconds, then milliseconds, microseconds, nanoseconds."""
    a = abs(number)
    if a < Decimal(10) ** 11:
        return "Seconds"
    if a < Decimal(10) ** 14:
        return "Milliseconds"
    if a < Decimal(10) ** 17:
        return "Microseconds"
    return "Nanoseconds"


def from_number(text: str, unit: str) -> tuple[int, str]:
    if unit not in UNITS:
        fail("Choose the unit: Auto, Seconds, Milliseconds, Microseconds or Nanoseconds.")
    s = text.replace(",", "").replace("_", "")
    if len(s) > 40:
        fail(f'"{text[:40]}…" is too long to be a timestamp.')
    try:
        n = Decimal(s)
    except InvalidOperation:
        fail(f'"{text}" is not a number.')
    if not n.is_finite():
        fail(f'"{text}" is not a number.')
    used = guess_unit(n) if unit == "Auto" else unit
    ns = n * SCALE[used]
    whole = int(ns.to_integral_value(rounding="ROUND_FLOOR"))
    return check_range(whole), used


ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ](\d{1,2}):(\d{2})(?::(\d{2})(?:[.,](\d{1,9}))?)?)?"
                 r"\s*(AM|PM)?\s*(Z|UTC|GMT|(?:UTC|GMT)?[+-]\d{1,2}(?::?\d{2})?)?", re.I)
SLASH = re.compile(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})(?:[T ,]+(\d{1,2}):(\d{2})(?::(\d{2})(?:[.,](\d{1,9}))?)?)?"
                   r"\s*(AM|PM)?\s*(Z|UTC|GMT|(?:UTC|GMT)?[+-]\d{1,2}(?::?\d{2})?)?", re.I)
WORDS = re.compile(r"(\d{1,2})\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})(?:[T ,]+(\d{1,2}):(\d{2})(?::(\d{2})(?:[.,](\d{1,9}))?)?)?"
                   r"\s*(AM|PM)?\s*(Z|UTC|GMT|(?:UTC|GMT)?[+-]\d{1,2}(?::?\d{2})?)?", re.I)


def _wall_ns(y, mo, d, h, mi, sec, frac, ampm, text) -> int:
    """Nanoseconds since 1970 of a wall-clock date as if it were UTC (the zone is applied by the caller)."""
    h, mi, sec = int(h or 0), int(mi or 0), int(sec or 0)
    if ampm:
        if not 1 <= h <= 12:
            fail(f'"{text}": with AM or PM the hour must be 1 to 12.')
        h = h % 12 + (12 if ampm.upper() == "PM" else 0)
    try:
        dt = datetime(int(y), int(mo), int(d), h, mi, sec)
    except ValueError:
        fail(f'"{text}" is not a real date and time (check the day, month and hour).')
    whole = (dt - EPOCH.replace(tzinfo=None)) // timedelta(seconds=1)
    return whole * NS + int((frac or "").ljust(9, "0") or 0)


def from_date(text: str, zone_minutes: int | None, order: str) -> int:
    t = text.strip()
    rfc = parsedate_tz(t) if re.search(r"[A-Za-z]{3},", t) else None  # e-mail style: Thu, 17 Dec 2026 09:30:00 +0000
    if rfc:
        y, mo, d, h, mi, sec, *_rest, off = rfc
        wall = _wall_ns(y, mo, d, h, mi, sec, "", None, text)
        return check_range(wall - (off or 0) * NS)
    for pattern in (ISO, SLASH, WORDS):
        m = pattern.fullmatch(t)
        if not m:
            continue
        a, b, c, h, mi, sec, frac, ampm, zone = m.groups()
        if pattern is ISO:
            y, mo, d = a, b, c
        elif pattern is SLASH:
            y = c
            d, mo = (a, b) if order == ORDERS[0] else (b, a)
        else:
            mon = MONTHS.get(b[:3].lower())
            if mon is None:
                fail(f'"{b}" is not a month name.')
            y, mo, d = c, mon, a
        wall = _wall_ns(y, mo, d, h, mi, sec, frac, ampm, text)
        if zone:
            minutes = parse_zone(zone)[1]
        elif zone_minutes is None:  # this computer's zone: its offset at (about) that moment
            minutes = offset_at(wall, None)
            minutes = offset_at(wall - minutes * 60 * NS, None)
        else:
            minutes = zone_minutes
        return check_range(wall - minutes * 60 * NS)
    fail(f'"{text}" is neither a number nor a date. Use forms like 1700000000, 2026-12-17 14:30, '
         '17/12/2026 2:30 PM or 17 Dec 2026.')


def parse(text: str, unit: str, zone_minutes: int | None, order: str) -> tuple[int, str]:
    """(nanoseconds since 1970 UTC, what the input was read as)."""
    if order not in ORDERS:
        fail("Choose the date order: day first or month first.")
    t = text.strip()
    if re.fullmatch(r"[+-]?[\d,_]*\.?\d+", t) or re.fullmatch(r"[+-]?\d[\d,_]*\.", t):
        ns, used = from_number(t, unit)
        return ns, f"Unix {used.lower()}"
    return from_date(t, zone_minutes, order), "date"


# ---------- writing output ----------

def _frac(rem_ns: int) -> str:
    """'.123' for 123,000,000 ns, '' for none: only the digits that are there."""
    return ("." + f"{rem_ns:09d}".rstrip("0")) if rem_ns else ""


def unix_seconds(ns: int) -> str:
    s, rem = divmod(ns, NS)
    if ns < 0 and rem:  # -1.5 s is written -1.5, not -2 + .5
        return "-" + unix_seconds(-ns)
    return f"{s}{_frac(rem)}"


def wall_text(ns: int, offset_minutes: int = 0) -> tuple[str, str]:
    """('2023-11-14 22:13:20', 'Tuesday') of the moment seen at this offset."""
    local = ns + offset_minutes * 60 * NS
    s, rem = divmod(local, NS)
    try:
        dt = EPOCH.replace(tzinfo=None) + timedelta(seconds=s)
    except OverflowError:
        return "outside the years 1 to 9999", ""
    if not 1 <= dt.year <= 9999:
        return "outside the years 1 to 9999", ""
    text = f"{dt.year:04d}-{dt.month:02d}-{dt.day:02d} {dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}"
    return text + _frac(rem), DAYS[dt.weekday()]  # not strftime: its %Y and %A differ between systems


def excel_serial(ns: int, offset_minutes: int) -> str:
    """Days since 1899-12-30 of the wall time at this offset (as Excel stores dates), 1900-03-01 onwards."""
    local = ns + offset_minutes * 60 * NS
    day0 = (EXCEL_EPOCH - EPOCH.replace(tzinfo=None)) // timedelta(seconds=1) * NS
    if local < day0 + 61 * 86400 * NS:
        return "n/a (Excel dates start in March 1900)"
    days = Decimal(local - day0) / Decimal(86400 * NS)
    return f"{days:.6f}".rstrip("0").rstrip(".")


def filetime(ns: int) -> str:
    """Windows FILETIME: 100-nanosecond steps since 1601-01-01 UTC."""
    v = (ns + FILETIME_EPOCH_S * NS) // 100
    return str(v) if v >= 0 else "n/a (before 1601)"


def relative(ns: int, now_ns: int) -> str:
    """How far from now, exactly: '5 hours 30 minutes ago', 'in 3 days 4 hours', '20,803 days ago (about 57
    years)'. Days are not turned into months or years, whose length varies; the 'about' uses 365.2425 days."""
    diff = ns - now_ns
    secs = abs(diff) // NS
    if secs < 1:
        return "now"
    days, rest = divmod(secs, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, seconds = divmod(rest, 60)

    def unit(n, name):
        return f"{n:,} {name}{'s' if n != 1 else ''}"

    if days >= 2:
        text = unit(days, "day") + (f" (about {days / 365.2425:,.0f} years)" if days >= 730 else
                                    f" (about {days / 30.436875:,.0f} months)" if days >= 61 else "")
    elif days:
        text = unit(days, "day") + (" " + unit(hours, "hour") if hours else "")
    elif hours:
        text = unit(hours, "hour") + (" " + unit(minutes, "minute") if minutes else "")
    elif minutes:
        text = unit(minutes, "minute") + (" " + unit(seconds, "second") if seconds else "")
    else:
        text = unit(seconds, "second")
    return f"in {text}" if diff > 0 else f"{text} ago"


def convert(lines: list[str], unit: str, zone_text: str, order: str, now_ns: int) -> tuple[list[list], str]:
    """Rows [input, read as, Unix seconds, Unix milliseconds, UTC, in the zone, day] and the zone's label."""
    zone_label, zone = parse_zone(zone_text)
    values = [ln.strip() for ln in lines if ln.strip()]
    if not values:
        fail("Type a Unix timestamp (like 1700000000) or a date (like 2026-12-17 14:30), one per line.")
    if len(values) > MAX_LINES:
        fail(f"Convert at most {MAX_LINES:,} lines at a time.")
    rows = []
    for no, v in enumerate(values, 1):
        try:
            ns, how = parse(v, unit, zone, order)
        except InputError as e:  # say which line is wrong when there are many
            if len(values) > 1:
                fail(f"Line {no}: {e}")
            raise
        off = offset_at(ns, zone)
        utc, _ = wall_text(ns)
        here, day = wall_text(ns, off)
        rows.append([v, how, unix_seconds(ns), str(ns // 10 ** 6), utc + " UTC", f"{here} {fmt_offset(off)}", day,
                     excel_serial(ns, off), filetime(ns), relative(ns, now_ns)])
    return rows, zone_label
