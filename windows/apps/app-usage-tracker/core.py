"""App Usage Tracker core: which program is in front, sampled every few seconds while the tracker window is
open, written to a CSV log you choose, and summed up by program and by day.

Each sample asks Windows which window is in front (app.py, with GetForegroundWindow and the program's file
name). The time from one sample to the next is counted for the program that was in front. When nobody has
touched the keyboard or mouse for the "away" time, the time since the last touch is moved to "Away", so a PC
left on over lunch does not count as hours of work. A gap much longer than the sampling interval (the PC
slept, or the window was frozen) is not counted.

Privacy: nothing is sent anywhere. Window titles (which can hold e-mail subjects or file names) are written
only when you tick that option; otherwise just the program's name. It records only while its window is open
and recording; it does not start with Windows and cannot see what happened while it was closed. Store apps
may all show as ApplicationFrameHost.exe, because that is the program Windows reports for them.
"""
from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from smallapps_win.files import csv_safe_cell
from smallapps_win.live import Display, LiveView, Tick, clock, parse_date_time
from smallapps_win.spec import InputError, Result, fail, number

LOG_COLUMNS = ["Date", "Start", "End", "Seconds", "App", "Window title"]
AWAY = "Away (no keyboard or mouse)"
UNKNOWN = "(unknown)"
GROUPS = ["By app", "By day", "By app and day"]
WRITE_EVERY = 60        # seconds between writes to the log while recording (and when paused or closed)
MAX_PENDING = 20000     # rows kept in memory while the log cannot be written (open in Excel...)
ROW_MAX = 300           # seconds: a long stretch in one program is written as rows of at most 5 minutes
# ---------- the CSV log (append only, read back, rolled back if the new rows do not read back) ----------

MAX_LOG_BYTES = 50 * 1024 * 1024


def cell_out(value) -> str:
    """A cell as written to the CSV: text Excel would run as a formula gets a leading ' (csv_safe_cell); text that
    already starts with ' gets one more, so cell_in gives back exactly what was written."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] == "'" else csv_safe_cell(s)


def cell_in(t: str) -> str:
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    return t[1:] if t[:1] == "'" and t[1:2] in ("=", "+", "-", "@", "'", "\t", "\n") else t


def log_path(value, label: str, *, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail(f"Choose the {label} (a .csv file; type a new name to start a new one).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".xlsm", ".ods"):
        fail(f"{p.name} is an Excel file. Use a .csv file (Excel opens and saves CSV).")
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the {label} a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a file.")
    if must_exist and not p.is_file():
        fail(f"There is no {label} at {p} yet.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def _decode(raw: bytes, name: str) -> str:
    if raw[:2] == b"PK":
        fail(f"{name} is really an Excel file. In Excel use Save As, CSV.")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _header_map(header: list[str], columns: list[str], name: str) -> dict[str, int]:
    keys = [" ".join(c.split()).casefold() for c in header]
    where = {}
    for col in columns:
        if col.casefold() not in keys:
            fail(f"{name} was not made by this app: its first row has no \"{col}\" column. "
                 f"Its first row should be: {', '.join(columns)}.")
        where[col] = keys.index(col.casefold())
    return where


def read_log(path: Path, columns: list[str]) -> list[tuple[int, dict]]:
    """[(spreadsheet row number, {column: text})] for every non-blank row under the header row."""
    try:
        if path.stat().st_size > MAX_LOG_BYTES:
            fail(f"{path.name} is larger than 50 MB. Start a new file, or split this one in Excel.")
        raw = path.read_bytes()
    except FileNotFoundError:
        fail(f"File not found: {path}")
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    try:
        rows = list(csv.reader(io.StringIO(_decode(raw, path.name))))
    except csv.Error as e:
        fail(f"{path.name} is not a readable CSV file ({e}).")
    h = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if h is None:
        return []
    where = _header_map(rows[h], columns, path.name)
    out = []
    for i in range(h + 1, len(rows)):
        r = rows[i]
        if any(c.strip() for c in r):
            out.append((i + 1, {c: cell_in(r[j].strip()) if j < len(r) else "" for c, j in where.items()}))
    return out


def append_log(path: Path, columns: list[str], rows: list[list]) -> None:
    """Add rows at the end of the CSV (made with a header row when new). Old rows are never rewritten. The new
    rows are read back; if they do not read back exactly, the file is cut back to what it was."""
    if not rows:
        return
    lines = [[cell_out(c) for c in r] for r in rows]

    def text(ls):
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\r\n").writerows(ls)
        return buf.getvalue()
    try:
        if not path.exists():
            head = io.StringIO()
            csv.writer(head, lineterminator="\r\n").writerow(columns)
            with open(path, "x", encoding="utf-8-sig", newline="") as f:   # BOM: Excel shows Urdu text
                f.write(head.getvalue() + text(lines))
            size = None
        else:
            size = path.stat().st_size
            with open(path, "rb") as f:
                start = f.read(65536)
                f.seek(max(0, size - 1))
                last = f.read(1)
            first = next(csv.reader(io.StringIO(_decode(start, path.name).split("\n", 1)[0])), [])
            if any(x.strip() for x in first):   # put each value under its own heading, even if moved in Excel
                where = _header_map(first, columns, path.name)
                width = max(len(first), max(where.values()) + 1)
                placed = []
                for ln in lines:
                    out = [""] * width
                    for c, v in zip(columns, ln):
                        out[where[c]] = v
                    placed.append(out)
                lines = placed
            if start.startswith((b"\xff\xfe", b"\xfe\xff")):
                fail(f"{path.name} is saved as Unicode text. In Excel use Save As, CSV UTF-8.")
            data = ("" if size == 0 or last in (b"\n", b"\r") else "\r\n") + text(lines)
            if size == 0:
                head = io.StringIO()
                csv.writer(head, lineterminator="\r\n").writerow(columns)
                data = "\ufeff" + head.getvalue() + data
            with open(path, "ab") as f:
                f.write(data.encode("utf-8"))
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except FileExistsError:
        fail(f"{path.name} was created by another program just now. Try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")
    try:                                      # read back only what was added, so a big log stays quick
        with open(path, "rb") as f:
            f.seek(size or 0)
            tail = f.read()
        got = [r for r in csv.reader(io.StringIO(_decode(tail, path.name))) if any(c.strip() for c in r)]
        if size is None or size == 0:
            got = got[1:]                     # the header row written with them
        ok = [[cell_in(c.strip()) for c in r] for r in got] == [[cell_in(x.strip()) for x in ln] for ln in lines]
    except (OSError, InputError, csv.Error):
        ok = False
    if not ok:
        try:
            if size is None:
                path.unlink()
            else:
                with open(path, "r+b") as f:
                    f.truncate(size)
        except OSError:
            fail(f"The new rows in {path.name} did not read back correctly and could not be taken out again. "
                 "Check the last rows in Excel.")
        fail(f"The new rows did not read back correctly from {path.name}, so they were taken out again. "
             "Check the file in Excel (it may have been changed while this app was writing).")


# ---------- sampling ----------

@dataclass(frozen=True)
class Sample:
    app: str
    title: str = ""


def settings(poll, idle) -> tuple[int, int]:
    p = int(number(poll, "Check every (seconds)", integer=True, minimum=1, maximum=60))
    i = int(number(idle if str(idle or "").strip() else "0", "Away after (minutes)", integer=True, minimum=0,
                   maximum=120))
    return p, i * 60


class Tracker:
    """Pure bookkeeping: feed it samples with explicit times, it builds log rows and totals."""

    def __init__(self, poll: int, idle_limit: int, titles: bool):
        self.poll, self.idle_limit, self.titles = poll, idle_limit, titles
        self.seg: dict | None = None
        self.last_mono: float | None = None
        self.totals: Counter = Counter()          # seconds per app in this session (Away included)
        self.rows: list[list] = []                # finished rows waiting to be written
        self.not_counted = 0.0                    # seconds of gaps (sleep, frozen window)
        self.touched: float | None = None         # when the keyboard or mouse was last used (steady clock)
        # rows closed since then, as (stretch, its end, row): held back, as they become Away if nobody comes back
        self.recent: list[tuple[dict, float, list]] = []

    @staticmethod
    def _row(s: dict) -> list:
        end = s["start"] + timedelta(seconds=s["secs"])
        return [f"{s['start']:%Y-%m-%d}", f"{s['start']:%H:%M:%S}", f"{end:%H:%M:%S}", str(int(round(s["secs"]))),
                s["app"], s["title"]]

    def _recent_to_away(self) -> None:
        """Move the part of the held-back rows after the last touch to Away."""
        for s, end_mono, row in self.recent:
            end = s["start"] + timedelta(seconds=s["secs"])
            back = min(s["secs"], end_mono - self.touched)
            s["secs"] -= back
            self.totals[s["app"]] -= back
            self.totals[AWAY] += back
            i = next(k for k, r in enumerate(self.rows) if r is row)
            parts = [s, {"app": AWAY, "title": "", "start": end - timedelta(seconds=back), "secs": back}]
            self.rows[i:i + 1] = [self._row(p) for p in parts if round(p["secs"]) >= 1]
        self.recent = []

    def _close(self, ends_at_touch: bool = False) -> None:
        s = self.seg
        self.seg = None
        if s and round(s["secs"]) >= 1:
            self.rows.append(self._row(s))
            if not ends_at_touch and s["app"] != AWAY and None not in (self.touched, self.last_mono) and self.last_mono > self.touched:
                self.recent.append((s, self.last_mono, self.rows[-1]))

    def _open(self, app: str, title: str, start: datetime) -> None:
        self.seg = {"app": app, "title": title, "start": start, "secs": 0.0}

    def _add(self, secs: float) -> None:
        if self.seg and secs > 0:
            self.seg["secs"] += secs
            self.totals[self.seg["app"]] += secs

    def step(self, mono: float, local: datetime, sample: Sample | None, idle_secs: float = 0.0) -> None:
        if self.last_mono is not None and self.seg:
            dt = max(0.0, mono - self.last_mono)
            limit = max(3 * self.poll, 60)
            if dt > limit:                         # the PC slept or the window froze: count one interval only
                self._add(self.poll)
                self.not_counted += dt - self.poll
                self._close()
            else:
                self._add(dt)
        self.last_mono = mono
        self.touched = mono - idle_secs if self.idle_limit else None
        self.recent = [r for r in self.recent if self.touched is not None and r[1] > self.touched]
        away = bool(self.idle_limit) and idle_secs >= self.idle_limit
        if away:
            self._recent_to_away()
        app = AWAY if away else ((sample.app.strip() or UNKNOWN) if sample else UNKNOWN)
        title = "" if away or not (self.titles and sample) else " ".join(sample.title.split())[:200]
        s = self.seg
        if s and s["app"] == app and s["title"] == title and s["start"].date() == local.date() \
                and s["secs"] < ROW_MAX:
            return
        if s and s["app"] == app and s["title"] == title and s["start"].date() == local.date():
            self._close()                          # the same program: start a new row every 5 minutes
            self._open(app, title, local)
            return
        if away and s and s["app"] != AWAY:        # the last idle_secs were really away from the PC
            back = min(idle_secs, s["secs"])
            s["secs"] -= back
            self.totals[s["app"]] -= back
            self._close(ends_at_touch=True)
            self._open(app, title, local - timedelta(seconds=back))
            self._add(back)
            return
        self._close()
        self._open(app, title, local)

    def stop(self) -> None:
        """Recording paused: the open stretch becomes a row (counted up to the last sample)."""
        self._close()
        self.last_mono = None
        self.recent = []

    def take_rows(self, flush: bool = False) -> list[list]:
        if flush and self.seg:
            app, title, s = self.seg["app"], self.seg["title"], self.seg
            nxt = s["start"] + timedelta(seconds=s["secs"])
            self._close()
            self._open(app, title, nxt)
        if flush:
            self.recent = []
        held = [row for _, _, row in self.recent]
        rows = [r for r in self.rows if not any(r is h for h in held)]
        self.rows = held
        return rows


# ---------- the live window ----------

class UsageView(LiveView):
    title = "App usage"
    buttons = (("start", "Start recording"), ("pause", "Pause"), ("write", "Write to log now"))
    tick_ms = 1000
    big_font = 40
    state_file = "settings.json"

    def __init__(self, poll: int, idle_limit: int, titles: bool, log: Path | None,
                 probe: Callable[[], Sample | None] | None = None, idle_probe: Callable[[], float] | None = None,
                 available: bool = True):
        self.tracker = Tracker(poll, idle_limit, titles)
        self.log = log
        self.probe, self.idle_probe, self.available = probe, idle_probe, available
        self.running = False
        self.last_poll: float | None = None
        self.now: datetime | None = None
        self.msg = ""
        self.written = 0
        self.last_write: float | None = None

    # saved settings (the log file and options), so the tracker opens ready next time
    def state(self):
        self._write(flush=True)        # the window calls state() when it closes: keep the last stretch
        return {"poll": self.tracker.poll, "idle": self.tracker.idle_limit // 60, "titles": self.tracker.titles,
                "log": str(self.log) if self.log else ""}

    def restore(self, data, from_form: bool) -> None:
        if from_form or not isinstance(data, dict):
            return
        try:
            poll, idle = settings(data.get("poll", self.tracker.poll), data.get("idle", self.tracker.idle_limit // 60))
            log = log_path(data["log"], "usage log", must_exist=False) if data.get("log") else None
        except (InputError, TypeError) as e:
            self.msg = f"Saved settings could not be used ({e}). Open Settings… to choose them again."
            return
        self.tracker = Tracker(poll, idle, bool(data.get("titles")))
        self.log = log

    def _write(self, flush: bool = False) -> None:
        rows = self.tracker.take_rows(flush)
        if not rows:
            return
        if not self.log:
            return                       # no log chosen: totals are kept for this session only
        try:
            append_log(self.log, LOG_COLUMNS, rows)
            self.written += len(rows)
        except InputError as e:
            self.tracker.rows = (rows + self.tracker.rows)[-MAX_PENDING:]   # kept and tried again
            self.msg = f"Not written yet: {e}"

    def _sample(self, t: Tick) -> None:
        try:
            sample = self.probe() if self.probe else None
            idle = float(self.idle_probe()) if self.idle_probe else 0.0
        except Exception as e:             # one failed look is counted as unknown, never stops recording
            sample, idle = None, 0.0
            self.msg = f"Could not read the window in front ({e})."
        self.tracker.step(t.mono, t.local, sample, idle)
        self.last_poll = t.mono

    def press(self, button: str, t: Tick) -> str | None:
        if button == "start":
            if not self.available:
                return "Recording works on Windows only; this PC cannot report the window in front."
            if not self.running:
                self.running = True
                self.msg = ""
                self._sample(t)
            return "Recording. Leave this window open (it can be minimised)."
        if button == "pause":
            if self.running:
                self._sample(t)
                self.running = False
                self.tracker.stop()
                self._write()
            return "Paused. Nothing is recorded until you press Start recording."
        if button == "write":
            if self.running:
                self._sample(t)
            self._write(flush=True)
            return f"Written to {self.log.name}." if self.log else "No log file chosen: open Settings… to pick one."
        return None

    def render(self, t: Tick) -> Display:
        self.now = t.local
        if self.running and (self.last_poll is None or t.mono - self.last_poll >= self.tracker.poll
                             or t.mono < self.last_poll):
            self._sample(t)
            if self.tracker.rows and (self.last_write is None or t.mono - self.last_write >= WRITE_EVERY
                                      or t.mono < self.last_write or len(self.tracker.rows) >= 50):
                self._write()
                self.last_write = t.mono
        tr = self.tracker
        active = sum(v for k, v in tr.totals.items() if k != AWAY)
        top = sorted(((k, v) for k, v in tr.totals.items() if k != AWAY and v >= 1), key=lambda kv: -kv[1])[:5]
        lines = [f"{k[:32]:<32} {clock(v):>8}  {100 * v / active:4.0f}%" for k, v in top] if active else []
        if tr.totals.get(AWAY, 0) >= 1:
            lines.append(f"{'Away':<32} {clock(tr.totals[AWAY]):>8}")
        lines.append(f"Log: {self.log.name} ({self.written} rows written)" if self.log else
                     "No log file: totals are kept only while this window is open.")
        if tr.not_counted >= 1:
            lines.append(f"Not counted (PC asleep or window frozen): {clock(tr.not_counted)}")
        if self.msg:
            lines.append(self.msg)
        if not self.available:
            sub = "Recording works on Windows only"
        elif self.running:
            sub = f"Recording · now: {tr.seg['app'] if tr.seg else UNKNOWN}"
        else:
            sub = "Paused - press Start recording" if tr.totals else "Press Start recording"
        return Display(big=clock(active), sub=sub, lines=lines, tone="normal" if self.running else "warn",
                       disabled={"start"} if self.running else {"pause"})


def make_view(values: dict, probe=None, idle_probe=None, available: bool = True) -> UsageView:
    poll, idle = settings(values.get("poll", "5"), values.get("idle", "5"))
    log_text = str(values.get("log") or "").strip()
    log = log_path(log_text, "usage log", must_exist=False) if log_text else None
    return UsageView(poll, idle, bool(values.get("titles")), log, probe, idle_probe, available)


# ---------- the summary ----------

def hms(secs: float) -> str:
    m = int(round(secs / 60))
    h, m = divmod(m, 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


def summary(values: dict) -> Result:
    group = values.get("group", GROUPS[0])
    if group not in GROUPS:
        fail("Choose how to group the time.")
    lo = parse_date_time(values.get("from"), "From date", need_time=False).date() if str(values.get("from") or "").strip() else None
    hi = parse_date_time(values.get("to"), "To date", need_time=False).date() if str(values.get("to") or "").strip() else None
    if lo and hi and hi < lo:
        fail("The To date is before the From date.")
    path = log_path(values.get("log"), "usage log", must_exist=True)
    per_app, per_day, per_both, bad = Counter(), defaultdict(Counter), Counter(), []
    app_days = defaultdict(set)
    for row, d in read_log(path, LOG_COLUMNS):
        try:
            day = parse_date_time(d["Date"], "Date", need_time=False).date()
            secs = number(d["Seconds"], "Seconds", minimum=0, maximum=86400)
            app = d["App"].strip()
            if not app:
                fail("no app name")
        except InputError:
            bad.append(row)
            continue
        if (lo and day < lo) or (hi and day > hi):
            continue
        per_app[app] += secs
        per_day[day][app] += secs
        per_both[(day, app)] += secs
        app_days[app].add(day)
    active = sum(v for k, v in per_app.items() if k != AWAY)
    away = per_app.get(AWAY, 0)
    days = sorted(per_day)
    if group == GROUPS[0]:
        cols = ["App", "Time", "Share of active time", "Days used"]
        rows = [[k, hms(v), f"{100 * v / active:.1f}%" if k != AWAY and active else "-", len(app_days[k])]
                for k, v in sorted(per_app.items(), key=lambda kv: (kv[0] == AWAY, -kv[1], kv[0].casefold()))]
    elif group == GROUPS[1]:
        cols = ["Date", "Active time", "Most used", "Away"]
        rows = []
        for dd in days:
            c = per_day[dd]
            used = [(k, v) for k, v in c.items() if k != AWAY]
            best = max(used, key=lambda kv: (kv[1], kv[0]), default=None)
            rows.append([f"{dd:%Y-%m-%d %a}", hms(sum(v for _, v in used)),
                         f"{best[0]} ({hms(best[1])})" if best else "-", hms(c.get(AWAY, 0))])
    else:
        cols = ["Date", "App", "Time"]
        rows = [[f"{dd:%Y-%m-%d}", k, hms(v)] for (dd, k), v in
                sorted(per_both.items(), key=lambda kv: (kv[0][0], kv[0][1] == AWAY, -kv[1], kv[0][1].casefold()))]
    top = max(((k, v) for k, v in per_app.items() if k != AWAY), key=lambda kv: kv[1], default=None)
    items = [("Active time", hms(active)), ("Away", hms(away)),
             ("Days", f"{len(days)}" + (f" ({days[0]:%d %b} to {days[-1]:%d %b %Y})" if days else "")),
             ("Average active time per day", hms(active / len(days)) if days else "-"),
             ("Most used", f"{top[0]} ({hms(top[1])})" if top else "-")]
    note = ""
    if bad:
        note = (f"{len(bad)} row(s) could not be read and were left out (spreadsheet row "
                + ", ".join(map(str, bad[:5])) + (" ..." if len(bad) > 5 else "") + "). ")
    note += "Only time while the tracker was open and recording is in the log."
    return Result(items=items, columns=cols, rows=rows, note=note)
