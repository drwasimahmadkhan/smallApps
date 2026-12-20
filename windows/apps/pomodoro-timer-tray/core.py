"""Pomodoro Timer core: focus and break blocks (25 / 5 / 15 minutes by default, a long break after every 4th
focus), a small always-on-top live window that counts them down, and an optional CSV log of finished
pomodoros with a summary by day or by task.

The smallApps framework has no system-tray icon, so the "tray" timer is a small window that stays on top of
other windows (untick "Keep on top" to let it go behind). It runs only while it is open. A focus block is
counted when it runs to the end; a skipped or reset one is not. When the window was not updating (the PC
was asleep) and a block is found finished more than 2 minutes late, it is not counted and nothing starts by
itself, because nobody was there to work or rest.
"""
from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from smallapps_win.files import csv_safe_cell
from smallapps_win.live import Display, LiveView, Stopwatch, Tick, countdown, parse_date_time, parse_time_of_day
from smallapps_win.spec import InputError, Result, fail, number

FOCUS, SHORT, LONG = "Focus", "Short break", "Long break"
SHOW = ["Session plan", "Log summary by day", "Log summary by task"]
LOG_COLUMNS = ["Date", "Start", "End", "Minutes", "Task"]
LATE_LIMIT = 120          # seconds: a block found finished later than this (PC asleep) is not counted
MAX_TASK = 80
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


# ---------- settings and the plan ----------

def settings(focus, short, long_, every) -> tuple[int, int, int, int]:
    """(focus, short break, long break) in seconds and how many focus blocks come before a long break."""
    f = round(number(focus, "Focus minutes", minimum=5, maximum=120) * 60)
    s = round(number(short, "Short break minutes", minimum=1, maximum=30) * 60)
    n = int(number(every or "0", "Long break after how many focus blocks", integer=True, minimum=0, maximum=12))
    lb = round(number(long_ or "0", "Long break minutes", minimum=0, maximum=60) * 60)
    if n and not lb:
        fail("Give the long break's minutes, or set 'Long break after' to 0 for no long breaks.")
    if n and lb < s:
        fail("The long break should be at least as long as the short break.")
    return f, s, lb, n


def task_name(value) -> str:
    t = " ".join(str(value or "").split())
    if len(t) > MAX_TASK:
        fail(f"The task name is too long (at most {MAX_TASK} characters).")
    return t


def cycle(f: int, s: int, lb: int, n: int) -> list[tuple[str, int]]:
    """One round of blocks: n focus blocks, each followed by a short break, the last by the long break."""
    if not n:
        return [(FOCUS, f), (SHORT, s)]
    out = []
    for i in range(n):
        out += [(FOCUS, f), (LONG, lb) if i == n - 1 else (SHORT, s)]
    return out


def mins(secs: float) -> str:
    return f"{secs / 60:g}"


def hm(secs: float) -> str:
    h, m = divmod(int(round(secs / 60)), 60)
    return f"{h} h {m} min" if h else f"{m} min"


def plan(start: str, count, f: int, s: int, lb: int, n: int, day: datetime) -> Result:
    """The clock times of `count` pomodoros started at `start` on `day` (no break after the last one)."""
    k = int(number(count, "Pomodoros to plan", integer=True, minimum=1, maximum=24))
    h, m = parse_time_of_day(start, "Start time")
    t0 = t = day.replace(hour=h, minute=m, second=0, microsecond=0)
    blocks, rows, done, i = cycle(f, s, lb, n), [], 0, 0
    totals = Counter()
    while done < k:
        kind, secs = blocks[i % len(blocks)]
        end = t + timedelta(seconds=secs)
        nxt = "" if end.date() == t0.date() else f" (+{(end.date() - t0.date()).days} day)"
        rows.append([len(rows) + 1, f"{t:%H:%M}", f"{end:%H:%M}{nxt}", kind, mins(secs)])
        totals[kind] += secs
        done += kind == FOCUS
        t, i = end, i + 1
    items = [("Finish at", f"{t:%H:%M}" + ("" if t.date() == t0.date() else " (next day)")),
             ("Pomodoros", f"{k} ({hm(totals[FOCUS])} of focus)"),
             ("Breaks", f"{hm(totals[SHORT] + totals[LONG])} ({sum(1 for r in rows if r[3] != FOCUS)} breaks)"),
             ("Whole session", hm((t - t0).total_seconds()))]
    return Result(items=items, columns=["#", "From", "To", "What", "Minutes"], rows=rows,
                  note="No break is planned after the last pomodoro.")


# ---------- the log summary ----------

def _day(text: str) -> date:
    return parse_date_time(text, "Date", need_time=False).date()


def summary(path_text, start_text, end_text, by: str) -> Result:
    lo = parse_date_time(start_text, "From date", need_time=False).date() if str(start_text or "").strip() else None
    hi = parse_date_time(end_text, "To date", need_time=False).date() if str(end_text or "").strip() else None
    if lo and hi and hi < lo:
        fail("The To date is before the From date.")
    path = log_path(path_text, "pomodoro log", must_exist=True)
    per_day, per_task, bad = defaultdict(lambda: [0, 0.0]), defaultdict(lambda: [0, 0.0]), []
    days = set()
    for row, d in read_log(path, LOG_COLUMNS):
        try:
            when = _day(d["Date"])
            minutes = number(d["Minutes"], "Minutes", minimum=0.5, maximum=240)
        except InputError:
            bad.append(row)
            continue
        if (lo and when < lo) or (hi and when > hi):
            continue
        task = d["Task"].strip() or "(no task name)"
        days.add(when)
        for bucket, key in ((per_day, when), (per_task, task)):
            bucket[key][0] += 1
            bucket[key][1] += minutes
    total = sum(v[0] for v in per_day.values())
    focus = sum(v[1] for v in per_day.values())
    if by == SHOW[2]:
        rows = [[k, v[0], f"{v[1]:g}", hm(v[1] * 60)] for k, v in sorted(per_task.items(), key=lambda kv: (-kv[1][1], kv[0].casefold()))]
        cols = ["Task", "Pomodoros", "Minutes", "Focus time"]
    else:
        rows = [[f"{k:%Y-%m-%d %a}", v[0], f"{v[1]:g}", hm(v[1] * 60)] for k, v in sorted(per_day.items())]
        cols = ["Date", "Pomodoros", "Minutes", "Focus time"]
    best = max(per_day.items(), key=lambda kv: (kv[1][0], kv[0]), default=None)
    items = [("Pomodoros", str(total)), ("Focus time", hm(focus * 60)),
             ("Days with pomodoros", str(len(days))),
             ("Average per day", f"{total / len(days):.1f}" if days else "-"),
             ("Best day", f"{best[0]:%Y-%m-%d} ({best[1][0]})" if best else "-")]
    note = ""
    if bad:
        note = (f"{len(bad)} row(s) could not be read and were left out (spreadsheet row "
                + ", ".join(map(str, bad[:5])) + (" ..." if len(bad) > 5 else "") + ").")
    if not total:
        note = (note + " " if note else "") + "No pomodoros in this log for these dates."
    return Result(items=items, columns=cols, rows=rows, note=note)


# ---------- the live window ----------

class PomodoroView(LiveView):
    title = "Pomodoro"
    buttons = (("start", "Start"), ("pause", "Pause"), ("skip", "Skip"), ("reset", "Reset"))
    tick_ms = 500
    big_font = 44
    on_top = True              # the framework has no tray icon: a small window kept on top stands in for it

    def __init__(self, f: int, s: int, lb: int, n: int, task: str = "", log: Path | None = None,
                 auto_breaks: bool = True, auto_focus: bool = False):
        self.blocks = cycle(f, s, lb, n)
        self.task, self.log = task, log
        self.auto_breaks, self.auto_focus = auto_breaks, auto_focus
        self.k = 0                       # which block (0 = the first focus)
        self.sw = Stopwatch()
        self.done = 0                    # focus blocks finished in this window
        self.focus_started: datetime | None = None
        self.pending: list[list] = []    # log rows not written yet (the file was open in Excel...)
        self.msg = ""

    def block(self) -> tuple[str, int]:
        return self.blocks[self.k % len(self.blocks)]

    def press(self, button: str, t: Tick) -> str | None:
        kind, _ = self.block()
        if button == "start":
            if not self.sw.running and kind == FOCUS and self.sw.elapsed(t.mono) == 0:
                self.focus_started = t.local
            self.sw.start(t.mono)
        elif button == "pause":
            self.sw.pause(t.mono)
        elif button == "skip":
            self.k += 1
            self.sw.reset()
            self.focus_started = None
            nxt = self.block()[0]
            if (self.auto_breaks if nxt != FOCUS else self.auto_focus):
                self._begin(t)
            return "Focus skipped (not counted)." if kind == FOCUS else "Break skipped."
        elif button == "reset":
            self.k, self.done, self.msg = 0, 0, ""
            self.sw.reset()
            self.focus_started = None
            return "Back to the first focus block. The log keeps what was already written."
        return None

    def _begin(self, t: Tick, late: float = 0.0) -> None:
        self.sw.start(t.mono - late)
        if self.block()[0] == FOCUS:
            self.focus_started = t.local - timedelta(seconds=late)

    def _write_log(self) -> None:
        if not self.log or not self.pending:
            return
        try:
            append_log(self.log, LOG_COLUMNS, self.pending)
            self.pending = []
        except InputError as e:
            self.msg = f"Not written to the log yet ({e}). It is tried again after the next pomodoro."

    def _finish(self, t: Tick, el: float) -> bool:
        """The current block ran out: count it, log it, move on. Returns True to chime."""
        kind, secs = self.block()
        late = el - secs
        ended = t.local - timedelta(seconds=late)
        self.msg = ""
        if kind == FOCUS:
            if late <= LATE_LIMIT:
                self.done += 1
                start = self.focus_started or ended - timedelta(seconds=secs)
                self.pending.append([f"{ended:%Y-%m-%d}", f"{start:%H:%M}", f"{ended:%H:%M}", mins(secs),
                                     self.task])
                self._write_log()
            else:
                self.msg = "The focus block ended while the PC was asleep or the window was not updating, " \
                           "so it was not counted."
        self.k += 1
        self.sw.reset()
        self.focus_started = None
        nxt = self.block()[0]
        if late <= LATE_LIMIT and (self.auto_breaks if nxt != FOCUS else self.auto_focus):
            self._begin(t, late)
        return late <= LATE_LIMIT

    def render(self, t: Tick) -> Display:
        kind, secs = self.block()
        el = self.sw.elapsed(t.mono)
        chime = False
        if self.sw.running and el >= secs:
            chime = self._finish(t, el)
            kind, secs = self.block()
            el = self.sw.elapsed(t.mono)
        left = secs - el
        in_round = sum(1 for b in self.blocks[:self.k % len(self.blocks) + 1] if b[0] == FOCUS)
        per_round = sum(1 for b in self.blocks if b[0] == FOCUS)
        if kind == FOCUS:
            sub = f"Focus {in_round} of {per_round}" if per_round > 1 else "Focus"
        else:
            sub = f"{kind}: stand up, rest your eyes"
        if not self.sw.running:
            sub += " (paused)" if el else " - press Start"
        nk, ns = self.blocks[(self.k + 1) % len(self.blocks)]
        lines = [f"Pomodoros done: {self.done}" + (f"  ·  task: {self.task}" if self.task else ""),
                 f"Next: {nk.lower()} {mins(ns)} min"]
        if self.log:
            lines.append(f"Log: {self.log.name}" + (f" ({len(self.pending)} waiting to be written)" if self.pending else ""))
        if self.msg:
            lines.append(self.msg)
        tone = "done" if kind != FOCUS else ("warn" if self.sw.running and left <= 60 else "normal")
        return Display(big=countdown(left), sub=sub, lines=lines, tone=tone, chime=chime,
                       disabled={"start"} if self.sw.running else {"pause"})


def make_view(values: dict) -> PomodoroView:
    f, s, lb, n = settings(values.get("focus"), values.get("short"), values.get("long"), values.get("every"))
    log_text = str(values.get("log") or "").strip()
    log = log_path(log_text, "pomodoro log", must_exist=False) if log_text else None
    return PomodoroView(f, s, lb, n, task_name(values.get("task")), log, bool(values.get("auto_breaks", True)),
                        bool(values.get("auto_focus", False)))


def run(values: dict, now: datetime) -> Result:
    f, s, lb, n = settings(values.get("focus"), values.get("short"), values.get("long"), values.get("every"))
    show = values.get("show", SHOW[0])
    if show not in SHOW:
        fail("Choose what to show.")
    if show == SHOW[0]:
        start = str(values.get("start") or "").strip() or f"{now:%H:%M}"
        return plan(start, values.get("count", "4"), f, s, lb, n, now)
    return summary(values.get("log"), values.get("from"), values.get("to"), show)
