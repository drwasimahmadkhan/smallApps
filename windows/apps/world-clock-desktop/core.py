"""World Clock core: the time in many cities, with their summer-time (DST) rules built in.

Python on Windows has no time-zone database unless the tzdata package is installed, and this app may not
depend on it, so each city carries its standard UTC offset and, where it has summer time, one of these
rules (the rules in force in 2026):

  EU  Europe and the UK: summer time from the last Sunday of March 01:00 UTC to the last Sunday of
      October 01:00 UTC (the same instant everywhere in Europe).
  US  USA and Canada: from the second Sunday of March 02:00 local to the first Sunday of November 02:00
      local.
  AU  South-east Australia (Sydney, Melbourne, Canberra, Hobart, Adelaide): from the first Sunday of
      October 02:00 local standard time to the first Sunday of April 03:00 local summer time.
  NZ  New Zealand: from the last Sunday of September 02:00 to the first Sunday of April 03:00.

Places that change their rules often or by decree each year (Egypt, Morocco, Chile, Israel, Lebanon...)
are left out rather than shown wrong. Governments do change rules: dates are accepted from 2025 to 2099 (Kazakhstan, for one, changed its offset in 2024),
and the rules are those known when this app was written.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from smallapps_win.live import Display, LiveView, Tick, parse_date_time, parse_time_of_day
from smallapps_win.spec import Result, fail

FIRST_YEAR, LAST_YEAR = 2025, 2099
MAX_CITIES = 40
FMT24, FMT12 = "24-hour", "12-hour"


@dataclass(frozen=True)
class Zone:
    name: str
    std: int            # standard time, minutes east of UTC
    rule: str = ""      # "", "EU", "US", "AU" or "NZ"
    iana: str = ""      # the matching IANA zone, used only by tests to cross-check
    aliases: tuple = ()


ZONES = [
    Zone("Karachi", 300, iana="Asia/Karachi", aliases=("pakistan", "lahore", "islamabad", "rawalpindi",
                                                        "peshawar", "quetta", "multan", "faisalabad", "pkt")),
    Zone("Dubai", 240, iana="Asia/Dubai", aliases=("uae", "abu dhabi", "sharjah", "ajman")),
    Zone("Muscat", 240, iana="Asia/Muscat", aliases=("oman",)),
    Zone("Riyadh", 180, iana="Asia/Riyadh", aliases=("saudi arabia", "jeddah", "makkah", "mecca", "madinah",
                                                      "medina", "dammam", "ksa")),
    Zone("Doha", 180, iana="Asia/Qatar", aliases=("qatar",)),
    Zone("Kuwait City", 180, iana="Asia/Kuwait", aliases=("kuwait",)),
    Zone("Manama", 180, iana="Asia/Bahrain", aliases=("bahrain",)),
    Zone("Baghdad", 180, iana="Asia/Baghdad", aliases=("iraq",)),
    Zone("Istanbul", 180, iana="Europe/Istanbul", aliases=("turkey", "turkiye", "ankara")),
    Zone("Moscow", 180, iana="Europe/Moscow", aliases=("russia",)),
    Zone("Nairobi", 180, iana="Africa/Nairobi", aliases=("kenya",)),
    Zone("Tehran", 210, iana="Asia/Tehran", aliases=("iran",)),
    Zone("Kabul", 270, iana="Asia/Kabul", aliases=("afghanistan",)),
    Zone("Tashkent", 300, iana="Asia/Tashkent", aliases=("uzbekistan",)),
    Zone("Delhi", 330, iana="Asia/Kolkata", aliases=("india", "new delhi", "mumbai", "kolkata", "chennai",
                                                      "bangalore", "bengaluru")),
    Zone("Colombo", 330, iana="Asia/Colombo", aliases=("sri lanka",)),
    Zone("Kathmandu", 345, iana="Asia/Kathmandu", aliases=("nepal",)),
    Zone("Dhaka", 360, iana="Asia/Dhaka", aliases=("bangladesh",)),
    Zone("Almaty", 300, iana="Asia/Almaty", aliases=("kazakhstan",)),
    Zone("Bangkok", 420, iana="Asia/Bangkok", aliases=("thailand",)),
    Zone("Jakarta", 420, iana="Asia/Jakarta", aliases=("indonesia",)),
    Zone("Beijing", 480, iana="Asia/Shanghai", aliases=("china", "shanghai", "guangzhou", "shenzhen")),
    Zone("Hong Kong", 480, iana="Asia/Hong_Kong"),
    Zone("Singapore", 480, iana="Asia/Singapore"),
    Zone("Kuala Lumpur", 480, iana="Asia/Kuala_Lumpur", aliases=("malaysia",)),
    Zone("Perth", 480, iana="Australia/Perth"),
    Zone("Tokyo", 540, iana="Asia/Tokyo", aliases=("japan",)),
    Zone("Seoul", 540, iana="Asia/Seoul", aliases=("korea", "south korea")),
    Zone("Brisbane", 600, iana="Australia/Brisbane"),
    Zone("Adelaide", 570, "AU", iana="Australia/Adelaide"),
    Zone("Sydney", 600, "AU", iana="Australia/Sydney", aliases=("canberra",)),
    Zone("Melbourne", 600, "AU", iana="Australia/Melbourne"),
    Zone("Auckland", 720, "NZ", iana="Pacific/Auckland", aliases=("new zealand", "wellington")),
    Zone("London", 0, "EU", iana="Europe/London", aliases=("uk", "united kingdom", "england", "manchester",
                                                             "birmingham", "glasgow", "edinburgh")),
    Zone("Dublin", 0, "EU", iana="Europe/Dublin", aliases=("ireland",)),
    Zone("Lisbon", 0, "EU", iana="Europe/Lisbon", aliases=("portugal",)),
    Zone("Paris", 60, "EU", iana="Europe/Paris", aliases=("france",)),
    Zone("Berlin", 60, "EU", iana="Europe/Berlin", aliases=("germany", "frankfurt", "munich")),
    Zone("Madrid", 60, "EU", iana="Europe/Madrid", aliases=("spain", "barcelona")),
    Zone("Rome", 60, "EU", iana="Europe/Rome", aliases=("italy", "milan")),
    Zone("Amsterdam", 60, "EU", iana="Europe/Amsterdam", aliases=("netherlands",)),
    Zone("Brussels", 60, "EU", iana="Europe/Brussels", aliases=("belgium",)),
    Zone("Stockholm", 60, "EU", iana="Europe/Stockholm", aliases=("sweden",)),
    Zone("Oslo", 60, "EU", iana="Europe/Oslo", aliases=("norway",)),
    Zone("Copenhagen", 60, "EU", iana="Europe/Copenhagen", aliases=("denmark",)),
    Zone("Vienna", 60, "EU", iana="Europe/Vienna", aliases=("austria",)),
    Zone("Zurich", 60, "EU", iana="Europe/Zurich", aliases=("switzerland", "geneva")),
    Zone("Warsaw", 60, "EU", iana="Europe/Warsaw", aliases=("poland",)),
    Zone("Athens", 120, "EU", iana="Europe/Athens", aliases=("greece",)),
    Zone("Helsinki", 120, "EU", iana="Europe/Helsinki", aliases=("finland",)),
    Zone("Lagos", 60, iana="Africa/Lagos", aliases=("nigeria",)),
    Zone("Johannesburg", 120, iana="Africa/Johannesburg", aliases=("south africa", "cape town")),
    Zone("New York", -300, "US", iana="America/New_York", aliases=("washington", "boston", "miami",
                                                                     "atlanta", "us east", "est", "edt")),
    Zone("Toronto", -300, "US", iana="America/Toronto", aliases=("ottawa", "montreal")),
    Zone("Chicago", -360, "US", iana="America/Chicago", aliases=("houston", "dallas", "us central")),
    Zone("Denver", -420, "US", iana="America/Denver", aliases=("calgary",)),
    Zone("Phoenix", -420, iana="America/Phoenix", aliases=("arizona",)),
    Zone("Los Angeles", -480, "US", iana="America/Los_Angeles", aliases=("san francisco", "seattle",
                                                                           "vancouver", "us west", "pst")),
    Zone("Mexico City", -360, iana="America/Mexico_City", aliases=("mexico",)),
    Zone("Sao Paulo", -180, iana="America/Sao_Paulo", aliases=("são paulo", "brazil", "rio de janeiro")),
    Zone("Buenos Aires", -180, iana="America/Argentina/Buenos_Aires", aliases=("argentina",)),
    Zone("UTC", 0, iana="UTC", aliases=("gmt", "utc+0", "z")),
]
CITY_NAMES = [z.name for z in ZONES]
_LOOKUP = {}
for _z in ZONES:
    for _n in (_z.name, *_z.aliases):
        _LOOKUP[_n.lower()] = _z


def find_zone(name: str) -> Zone:
    key = " ".join(str(name or "").replace("_", " ").split()).lower()
    if not key:
        fail("Type a city name.")
    z = _LOOKUP.get(key)
    if z is None:
        fail(f"\"{name}\" is not in the list of cities. Try a nearby big city, e.g. Karachi, Dubai, London, "
             "New York. Places whose clock rules change every year (such as Cairo) are not included.")
    return z


# ---------- summer-time rules ----------

def nth_sunday(year: int, month: int, n: int) -> date:
    """n-th Sunday of a month (n = -1 for the last)."""
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(6 - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    d = nxt - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - 6) % 7)


def _at(d: date, hour: int, minus_minutes: int) -> datetime:
    """UTC instant of `hour`:00 on day d in a zone `minus_minutes` ahead of UTC."""
    return datetime(d.year, d.month, d.day, hour, tzinfo=timezone.utc) - timedelta(minutes=minus_minutes)


def is_summer(z: Zone, utc: datetime) -> bool:
    y = utc.year
    if z.rule == "EU":
        return _at(nth_sunday(y, 3, -1), 1, 0) <= utc < _at(nth_sunday(y, 10, -1), 1, 0)
    if z.rule == "US":
        return _at(nth_sunday(y, 3, 2), 2, z.std) <= utc < _at(nth_sunday(y, 11, 1), 2, z.std + 60)
    if z.rule == "AU":  # southern hemisphere: summer spans the new year
        return utc < _at(nth_sunday(y, 4, 1), 3, z.std + 60) or utc >= _at(nth_sunday(y, 10, 1), 2, z.std)
    if z.rule == "NZ":
        return utc < _at(nth_sunday(y, 4, 1), 3, z.std + 60) or utc >= _at(nth_sunday(y, 9, -1), 2, z.std)
    return False


def offset(z: Zone, utc: datetime) -> int:
    """Minutes ahead of UTC at that instant."""
    return z.std + (60 if is_summer(z, utc) else 0)


def to_local(z: Zone, utc: datetime) -> datetime:
    return (utc + timedelta(minutes=offset(z, utc))).replace(tzinfo=None)


def from_local(z: Zone, local: datetime) -> tuple[datetime, str]:
    """UTC instant of a local wall time in z, and a note when that wall time happens twice. A wall time
    that does not exist (skipped when clocks go forward) is refused."""
    hits = []
    for off in sorted({z.std + 60, z.std} if z.rule else {z.std}, reverse=True):
        utc = (local - timedelta(minutes=off)).replace(tzinfo=timezone.utc)
        if offset(z, utc) == off:
            hits.append(utc)
    if not hits:
        fail(f"{local:%Y-%m-%d %H:%M} does not exist in {z.name}: the clocks go forward an hour that night. "
             "Choose a time an hour later.")
    note = ""
    if len(hits) > 1:
        note = (f"{local:%H:%M} happens twice in {z.name} that night (the clocks go back); the first one, "
                "in summer time, is used.")
    return min(hits), note


def utc_label(minutes: int) -> str:
    sign = "+" if minutes >= 0 else "-"
    h, m = divmod(abs(minutes), 60)
    return f"UTC{sign}{h}" + (f":{m:02d}" if m else "")


def fmt_time(dt: datetime, style: str, seconds: bool = False) -> str:
    if style == FMT12:
        h = dt.hour % 12 or 12
        return f"{h}:{dt.minute:02d}" + (f":{dt.second:02d}" if seconds else "") + (" am" if dt.hour < 12 else " pm")
    return f"{dt:%H:%M}" + (f":{dt.second:02d}" if seconds else "")


def day_shift(local: datetime, ref: datetime) -> str:
    diff = (local.date() - ref.date()).days
    return "same day" if diff == 0 else f"{diff:+d} day"


def parse_cities(text: str) -> list[Zone]:
    names = [n.strip() for n in re.split(r"[,;\n]+", text or "") if n.strip()]
    if not names:
        fail("Type at least one city, one per line (for example London).")
    if len(names) > MAX_CITIES:
        fail(f"Use at most {MAX_CITIES} cities.")
    out, seen = [], set()
    for n in names:
        z = find_zone(n)
        if z.name not in seen:
            seen.add(z.name)
            out.append(z)
    return out


def parse_hours(text: str) -> tuple[int, int]:
    parts = [p for p in re.split(r"\s*(?:-|–|to)\s*", str(text or "").strip()) if p]
    if len(parts) != 2:
        fail("Working hours: write them like 09:00-17:00.")
    a, b = (h * 60 + m for h, m in (parse_time_of_day(p, "Working hours") for p in parts))
    if a == b:
        fail("Working hours: the start and end must differ.")
    return a, b


def in_hours(local: datetime, hours: tuple[int, int]) -> bool:
    m = local.hour * 60 + local.minute
    a, b = hours
    return a <= m < b if a < b else (m >= a or m < b)   # 22:00-06:00 night shifts wrap past midnight


def convert(when: str, from_city: str, cities: str, hours: str, style: str = FMT24, *,
            now_utc: datetime | None = None) -> Result:
    """The meeting time `when` (local time in from_city; empty = now) in every city."""
    src = find_zone(from_city)
    if str(when or "").strip() or now_utc is None:
        local = parse_date_time(when, "Meeting time")
    else:
        local = to_local(src, now_utc.astimezone(timezone.utc)).replace(second=0, microsecond=0)
    if not FIRST_YEAR <= local.year <= LAST_YEAR:
        fail(f"Meeting time: use a date from {FIRST_YEAR} to {LAST_YEAR}; clock rules of other years may differ.")
    work = parse_hours(hours)
    zones = parse_cities(cities)
    if src.name not in [z.name for z in zones]:
        zones.insert(0, src)
    utc, note = from_local(src, local)
    rows, ok = [], 0
    for z in zones:
        lt = to_local(z, utc)
        inside = in_hours(lt, work)
        ok += inside
        rows.append([z.name, f"{lt:%a %d %b}", fmt_time(lt, style), utc_label(offset(z, utc)),
                     "summer time" if is_summer(z, utc) else "", day_shift(lt, local),
                     "yes" if inside else "no"])
    items = [("UTC", f"{utc:%a %d %b %Y} {fmt_time(utc, style)}"),
             (f"In {src.name}", f"{local:%a %d %b %Y} {fmt_time(local, style)} ({utc_label(offset(src, utc))})"),
             ("Within working hours", f"{ok} of {len(zones)} cities"),
             ("Outside working hours", ", ".join(r[0] for r in rows if r[6] == "no") or "none")]
    notes = [note] if note else []
    notes.append("Working hours are checked by time of day only; check the day too (weekends differ by country).")
    return Result(items=items, columns=["City", "Day", "Time", "UTC offset", "Summer time", "Day vs. "
                                        + src.name, "In working hours"], rows=rows, note=" ".join(notes))


# ---------- live window ----------

class WorldClockView(LiveView):
    """Ticking clocks for the chosen cities. The first city is shown large."""
    title = "World clock"
    buttons = (("format", "12 / 24 hour"),)
    tick_ms = 500
    big_font = 46

    def __init__(self, zones: list[Zone], style: str = FMT24):
        if not zones:
            fail("Choose at least one city.")
        self.zones, self.style = zones, style

    def press(self, button: str, t: Tick) -> str | None:
        if button == "format":
            self.style = FMT12 if self.style == FMT24 else FMT24
        return None

    def render(self, t: Tick) -> Display:
        utc = t.utc.astimezone(timezone.utc)
        first = self.zones[0]
        lt0 = to_local(first, utc)
        lines = []
        for z in self.zones[1:]:
            lt = to_local(z, utc)
            shift = (lt.date() - lt0.date()).days
            extra = "" if shift == 0 else ("  (next day)" if shift > 0 else "  (previous day)")
            lines.append(f"{z.name:<14} {lt:%a %d %b}  {fmt_time(lt, self.style):>8}  "
                         f"{utc_label(offset(z, utc)):<9}{extra}")
        return Display(big=fmt_time(lt0, self.style, seconds=True),
                       sub=f"{first.name} · {lt0:%A %d %B %Y} · {utc_label(offset(first, utc))}"
                           + (" (summer time)" if is_summer(first, utc) else ""),
                       lines=lines)


def make_view(values: dict) -> WorldClockView:
    zones = parse_cities(values.get("cities", ""))
    src = find_zone(values.get("from_city", "Karachi"))
    if src.name not in [z.name for z in zones]:
        zones.insert(0, src)
    else:
        zones.sort(key=lambda z: z.name != src.name)
    return WorldClockView(zones, values.get("style", FMT24))
