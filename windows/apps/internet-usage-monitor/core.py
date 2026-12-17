"""Internet Usage Monitor core: how much data this PC downloaded and uploaded each day, and how much of a monthly
data bundle is left, from readings of Windows' network counters kept in a CSV log you choose.

Windows counts the bytes each network adapter has received and sent since it started (PowerShell
Get-NetAdapterStatistics: ReceivedBytes, SentBytes, for the PC's physical adapters: Wi-Fi, Ethernet, USB
modems). Those counters start again from 0 when the PC restarts (or the adapter is reset), and Windows keeps no
day-by-day record of them that an ordinary app can read. So the app takes readings, adds each one to the log,
and works out the usage between consecutive readings:
  - same adapter, same boot, counter grew      used = new - old
  - the PC restarted (boot time changed) or the counter went down          used = new (counted from 0 again)
  - a gap that crosses midnight is shared between the days in proportion to the time in each day.
Data used between the last reading before a restart and the restart itself cannot be known; take readings
often (or use "Keep recording") for a full count. 1 GB here is 1024 MB (1024^3 bytes), as Windows shows sizes.
The log is a plain CSV (Time, Adapter, Received bytes, Sent bytes, Boot): rows are only ever added at the end,
and a write that would leave the log unreadable is taken back out.
"""
from __future__ import annotations

import csv
import io
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from smallapps_win.files import csv_safe_cell
from smallapps_win.spec import InputError, Result, fail, number

NOW, RECORD, REPORT = "Take a reading now", "Keep recording (one reading every few minutes)", "Show usage from the log"
ACTIONS = [NOW, RECORD, REPORT]
COLUMNS = ["Time", "Adapter", "Received bytes", "Sent bytes", "Boot"]
GB = 1024 ** 3
MAX_BYTES = 2 ** 63 - 1
MAX_LOG = 50 * 1024 * 1024
MAX_GB = 100_000
SHOW_DAYS = 62
TIME_FMT = "%Y-%m-%d %H:%M:%S"


@dataclass
class Reading:
    time: datetime          # PC time, no time zone (the log is local)
    adapter: str
    rx: int
    tx: int
    boot: str
    row: int = 0


def size(n: float) -> str:
    n = max(0.0, float(n))
    for unit, f in (("GB", GB), ("MB", 1024 ** 2), ("KB", 1024)):
        if n >= f:
            return f"{n / f:,.2f} {unit}"
    return f"{n:,.0f} B"


def parse_stats(text: str) -> list[tuple[str, int, int]]:
    """[(adapter, received, sent)] from Get-NetAdapterStatistics JSON."""
    t = str(text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave unreadable network counters. Try again.")
    if isinstance(data, dict) and "value" in data and "Count" in data:
        data = data["value"]
    if isinstance(data, dict):
        data = [data]
    out = []
    for d in data if isinstance(data, list) else []:
        if not isinstance(d, dict):
            continue
        name = " ".join(str(d.get("Name") or "").split())
        rx, tx = d.get("ReceivedBytes"), d.get("SentBytes")
        if not name or not all(isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= MAX_BYTES
                                for x in (rx, tx)):
            continue
        out.append((name, rx, tx))
    return out


def log_path(value, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the log file (a .csv file; type a new name to start a new log).")
    p = Path(t)
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the log a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a log file.")
    if must_exist and not p.is_file():
        fail(f"There is no log at {p} yet. Take a reading first to start it.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def parse_time(text: str) -> datetime:
    s = str(text or "").strip()
    for fmt in (TIME_FMT, "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    fail(f"\"{s}\" is not a date and time like 2026-12-17 10:30:00.")


def _count(text: str, label: str) -> int:
    """A byte counter, read exactly (a float would round counters above 2^53)."""
    s = str(text or "").strip()
    if not re.fullmatch(r"[0-9]{1,19}", s) or int(s) > MAX_BYTES:
        fail(f"{label} must be a whole number of bytes, not \"{s[:30]}\".")
    return int(s)


def read_log(path: Path) -> list[Reading]:
    if not path.is_file():
        return []
    try:
        if path.stat().st_size > MAX_LOG:
            fail(f"{path.name} is larger than 50 MB. Start a new log file.")
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    text = raw.decode("utf-8-sig", errors="replace")
    rows = list(csv.reader(io.StringIO(text)))
    head = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if head is None:
        return []
    header = [c.strip().lower() for c in rows[head]]
    if header[:4] != [c.lower() for c in COLUMNS[:4]]:
        fail(f"{path.name} is not an Internet Usage Monitor log. Its first row should be: {', '.join(COLUMNS)}.")
    out = []
    for i in range(head + 1, len(rows)):
        r = rows[i]
        if not any(c.strip() for c in r):
            continue
        try:
            if len(r) < 4:
                fail("it has fewer than 4 columns")
            out.append(Reading(parse_time(r[0]), r[1].strip().lstrip("'"), _count(r[2], "Received bytes"),
                               _count(r[3], "Sent bytes"), r[4].strip() if len(r) > 4 else "", i + 1))
        except InputError as e:
            fail(f"Row {i + 1} of {path.name}: {e} Fix or delete that row in Excel.")
    return out


def append(path: Path, readings: list[Reading]) -> None:
    """Add rows at the end of the log (created with a header if new); if the log then cannot be read back,
    the file is put back exactly as it was."""
    existed = path.exists()
    old_size = path.stat().st_size if existed else 0
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    if not existed or old_size == 0:
        w.writerow(COLUMNS)
    for r in readings:
        w.writerow([r.time.strftime(TIME_FMT), csv_safe_cell(r.adapter), r.rx, r.tx, r.boot])
    data = buf.getvalue()
    try:
        if existed and old_size:
            with open(path, "rb") as f:
                f.seek(-1, 2)
                if f.read(1) not in (b"\n", b"\r"):
                    data = "\r\n" + data
        with open(path, "ab") as f:
            if not existed or old_size == 0:
                f.write(b"\xef\xbb\xbf")
            f.write(data.encode("utf-8"))
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")
    try:
        read_log(path)
    except InputError as e:
        try:
            if existed:
                with open(path, "r+b") as f:
                    f.truncate(old_size)
            else:
                path.unlink()
        except OSError:
            pass
        fail(f"The reading was not saved, because the log would then be unreadable: {e}")


def _spread(daily: dict, start: datetime, end: datetime, down: int, up: int) -> None:
    """Share bytes used between two readings over the days they span, in proportion to the time in each."""
    total = (end - start).total_seconds()
    if total <= 0 or start.date() == end.date():
        daily[end.date()][0] += down
        daily[end.date()][1] += up
        return
    t = start
    given_d = given_u = 0
    while t.date() < end.date():
        nxt = datetime.combine(t.date() + timedelta(days=1), datetime.min.time())
        share = (nxt - t).total_seconds() / total
        d, u = round(down * share), round(up * share)
        daily[t.date()][0] += d
        daily[t.date()][1] += u
        given_d, given_u = given_d + d, given_u + u
        t = nxt
    daily[end.date()][0] += down - given_d      # the rest, so the days add up exactly
    daily[end.date()][1] += up - given_u


def usage(readings: list[Reading], only: str = "") -> tuple[dict, dict]:
    """({day: [downloaded, uploaded]}, {day: readings}) from the log, for adapters whose name contains `only`."""
    only = only.lower()
    daily: dict = defaultdict(lambda: [0, 0])
    counts: dict = defaultdict(int)
    last: dict[str, Reading] = {}
    for r in sorted(readings, key=lambda r: (r.time, r.row)):
        if only and only not in r.adapter.lower():
            continue
        counts[r.time.date()] += 1
        prev = last.get(r.adapter.lower())
        last[r.adapter.lower()] = r
        if prev is None:
            continue
        restarted = (r.boot and prev.boot and r.boot != prev.boot) or r.rx < prev.rx or r.tx < prev.tx
        down, up = (r.rx, r.tx) if restarted else (r.rx - prev.rx, r.tx - prev.tx)
        _spread(daily, prev.time, r.time, down, up)
    return dict(daily), dict(counts)


def cycle_start(today: date, start_day: int) -> date:
    """The most recent bundle renewal day on or before today (start_day 1..28 exists in every month)."""
    if today.day >= start_day:
        return today.replace(day=start_day)
    y, m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    return date(y, m, start_day)


def next_cycle(start: date) -> date:
    y, m = (start.year, start.month + 1) if start.month < 12 else (start.year + 1, 1)
    return date(y, m, start.day)


def report(readings: list[Reading], v: dict, today: date, extra: list[tuple[str, str]] = ()) -> Result:
    only = " ".join(str(v.get("only") or "").split())
    if len(only) > 100:
        fail("The adapter filter can have at most 100 characters.")
    limit = number(str(v.get("limit") or "").strip() or "0", "Monthly data limit (GB)", minimum=0, maximum=MAX_GB)
    start_day = number(str(v.get("start_day") or "").strip() or "1", "Bundle renews on day", minimum=1, maximum=28,
                       integer=True)
    daily, counts = usage(readings, only)
    days = sorted(set(daily) | set(counts), reverse=True)
    rows = []
    for d in days[:SHOW_DAYS]:
        down, up = daily.get(d, [0, 0])
        rows.append([d.isoformat(), size(down), size(up), size(down + up), counts.get(d, 0)])
    cs = cycle_start(today, start_day)
    ce = next_cycle(cs)
    used = sum(sum(daily.get(cs + timedelta(days=i), [0, 0])) for i in range((today - cs).days + 1))
    today_used = sum(daily.get(today, [0, 0]))
    elapsed = (today - cs).days + 1
    length = (ce - cs).days
    items = list(extra) + [("Used today", size(today_used)),
                           (f"Used since {cs:%d %b} (this bundle month)", size(used)),
                           ("Average per day this month", size(used / elapsed))]
    if limit:
        left = limit * GB - used
        items.append(("Left of the monthly limit", f"{size(left)} of {limit:g} GB" if left >= 0 else
                      f"OVER the limit by {size(-left)}"))
        projected = used / elapsed * length
        items.append(("At this rate, by " + f"{ce - timedelta(days=1):%d %b}",
                      f"{size(projected)} ({projected / (limit * GB) * 100:.0f}% of the limit)"))
    adapters = sorted({r.adapter for r in readings if not only or only.lower() in r.adapter.lower()})
    items.append(("Adapters counted", ", ".join(adapters) or "none"))
    note = ("Usage is worked out between readings: take readings often, or use Keep recording, for a full count. "
            "Data used between the last reading and a restart is not known. 1 GB = 1024 MB.")
    if len([r for r in readings if not only or only.lower() in r.adapter.lower()]) < 2:
        note = "Take at least two readings (some time apart) to see usage. " + note
    return Result(items=items, columns=["Date", "Downloaded", "Uploaded", "Total", "Readings"], rows=rows, note=note)


def take(tools, when: datetime) -> list[Reading]:
    stats = parse_stats(tools.stats_json())
    if not stats:
        fail("Windows reported no network adapters with counters. Check that Wi-Fi or Ethernet is turned on.")
    boot = tools.boot_time()
    return [Reading(when, name, rx, tx, boot) for name, rx, tx in stats]


def record_settings(v: dict) -> tuple[float, float, int]:
    every = number(str(v.get("every") or "").strip() or "5", "Take a reading every (minutes)", minimum=1, maximum=60)
    hours = number(str(v.get("hours") or "").strip() or "8", "Keep recording for (hours)", minimum=0.1, maximum=24)
    return every, hours, int(hours * 60 // every) + 1


def describe(v: dict) -> str | None:
    if (v.get("action") or NOW) != RECORD:
        return None
    every, hours, count = record_settings(v)
    return (f"Take {count} readings, one every {every:g} minutes, for {hours:g} hours?\n\nThe app stays busy "
            "while it records. Each reading is saved to the log at once, so you can close the app to stop early.")


def run(v: dict, tools) -> Result:
    """tools: stats_json() -> text; boot_time() -> text; now() -> datetime (PC time); wait(seconds)."""
    action = v.get("action") or NOW
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = log_path(v.get("log"), must_exist=action == REPORT)
    report(read_log(path), v, tools.now().date())      # check every setting before taking any reading
    if action == REPORT:
        return report(read_log(path), v, tools.now().date())
    if action == NOW:
        got = take(tools, tools.now())
        append(path, got)
        extra = [("Reading saved", f"{got[0].time:%Y-%m-%d %H:%M} for {len(got)} adapter(s)")]
        return report(read_log(path), v, tools.now().date(), extra)
    every, hours, count = record_settings(v)
    for i in range(count):
        if i:
            tools.wait(every * 60)
        append(path, take(tools, tools.now()))
    extra = [("Readings taken", f"{count}, every {every:g} min")]
    return report(read_log(path), v, tools.now().date(), extra)
