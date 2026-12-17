"""Time Tracker (desktop) core: time spent per project, kept in a CSV time log.

Start timer adds a Start row (date and time), Stop timer adds a Stop row; time added by hand is one Logged
row with its minutes. Rows are only ever added at the end of the file, so the log can be checked in Excel.
The report adds up minutes per project, per day, or per day and project, for a chosen period. A timer that
runs past midnight is split at midnight between the two days. With a rate in rupees per hour the amount is
minutes x rate / 60, rounded to the paisa. Starting a new timer stops the running one at the same moment.
"""
from __future__ import annotations

# ---------- the book file: a CSV kept by the user, also readable in Excel ----------
# (the same small helpers are used by each smallApps book; kept in this file so the app stands alone)
import csv
import difflib
import io
import re
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from smallapps_win.spec import InputError, fail, number
from smallapps_win.files import csv_safe_cell

MAX_FILE = 50 * 1024 * 1024    # bytes; a book this big is not a personal book
MAX_TEXT = 120
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
FULL_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
               "november", "december"]
CSV_TYPES = [("CSV book", "*.csv"), ("All files", "*.*")]


def clean(value) -> str:
    """Trim and collapse runs of spaces, tabs and line breaks."""
    return " ".join(str(value if value is not None else "").split())


def key(value) -> str:
    """How names are matched: 'pay  BILLS ' and 'Pay bills' are the same."""
    return clean(value).casefold()


def text(value, label: str, *, required: bool = True, max_len: int = MAX_TEXT) -> str:
    t = clean(value)
    if required and not t:
        fail(f"Enter the {label.lower()}.")
    if len(t) > max_len:
        fail(f"{label} is too long (at most {max_len} characters).")
    if t[:1] in ("=", "+", "@"):
        fail(f"{label} cannot start with =, + or @ (Excel would treat it as a formula).")
    return t


def cell_out(value) -> str:
    """A cell as written into the CSV book. Text that Excel would run as a formula (it starts with = + - @, a tab
    or a return) gets a leading ' (files.csv_safe_cell); plain numbers like -1,250 stay numbers. Text that
    already starts with ' gets one more, so cell_in gives back exactly what was typed."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] == "'" else csv_safe_cell(s)


def cell_in(t: str) -> str:
    """Undo cell_out when the book is read back: '-5 kg comes back as -5 kg."""
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    return t[1:] if t[:1] == "'" and t[1:2] in ("=", "+", "-", "@", "'", "\t", "\n") else t


def long_text(value, label: str, *, required: bool = True, max_len: int = 20000) -> str:
    """Text that keeps its line breaks and indents (only blank lines at the ends are trimmed)."""
    t = str(value if value is not None else "").replace("\r\n", "\n").replace("\r", "\n")
    t = "\n".join(line.rstrip() for line in t.split("\n")).strip("\n")
    if required and not t.strip():
        fail(f"Enter the {label.lower()}.")
    if len(t) > max_len:
        fail(f"{label} is too long (at most {max_len:,} characters).")
    if "\x00" in t:
        fail(f"{label} has a hidden NUL character in it; paste it as plain text.")
    return t


def _date_parts(t: str, month_first: bool = False):
    t = t.strip()
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", t)
    if m:
        return int(m[1]), int(m[2]), int(m[3])
    m = re.fullmatch(r"(\d{1,2})[-/. ]+([A-Za-z]{3,9})[-/., ]+(\d{2}|\d{4})", t)
    if m and m[2][:3].lower() in MONTHS and FULL_MONTHS[MONTHS.index(m[2][:3].lower())].startswith(m[2].lower()):
        y = int(m[3])
        return (2000 + y if y < 100 else y), MONTHS.index(m[2][:3].lower()) + 1, int(m[1])
    m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})", t)
    if m:
        y = int(m[3])
        a, b = int(m[1]), int(m[2])
        d, mo = (b, a) if month_first else (a, b)
        return (2000 + y if y < 100 else y), mo, d
    return None


def parse_date(value, label: str, *, month_first: bool = False) -> date:
    """16-12-2026, 16/12/2026, 2026-12-16, 16-Dec-2026 or 16-Dec-26 (Excel's way). Day comes first."""
    t = clean(value)
    if not t:
        fail(f"Enter the {label.lower()}.")
    parts = _date_parts(t, month_first)
    try:
        d = date(*parts) if parts else None
    except ValueError:
        d = None
    if d is None:
        fail(f"{label} \"{t}\" is not a date. Write it day first, e.g. 16-12-2026.")
    if not 1990 <= d.year <= 2100:
        fail(f"{label} {t} is outside the years 1990 to 2100.")
    return d


def optional_date(value, label: str, today: date) -> date:
    """Empty means today."""
    return parse_date(value, label) if clean(value) else today


def show_date(d: date) -> str:
    """16-Dec-2026: written this way the month can never be mistaken for the day."""
    return f"{d.day:02d}-{MONTHS[d.month - 1].title()}-{d.year}"


def parse_time(value, label: str) -> time:
    """9:30, 09:30, 21:30, 9:30 pm, 9 pm or 9.30 -> a time of day."""
    t = clean(value).lower().replace(" ", "")
    m = re.fullmatch(r"(\d{1,2})(?:[:.](\d{2}))?(?:[:.](\d{2}))?(am|pm|a\.m\.|p\.m\.)?", t)
    if not m or (m[2] is None and not m[4]):
        fail(f"{label} \"{clean(value)}\" is not a time. Write it like 9:30, 21:30 or 9:30 pm.")
    h, mi, s = int(m[1]), int(m[2] or 0), int(m[3] or 0)
    if m[4]:
        if not 1 <= h <= 12:
            fail(f"{label} \"{clean(value)}\": with am or pm the hour must be 1 to 12.")
        h = h % 12 + (12 if m[4].startswith("p") else 0)
    if h > 23 or mi > 59 or s > 59:
        fail(f"{label} \"{clean(value)}\" is not a time of day (00:00 to 23:59).")
    return time(h, mi, s)


def show_time(t: time) -> str:
    return f"{t.hour:02d}:{t.minute:02d}"


def book_path(value, *, must_exist: bool, what: str = "book") -> Path:
    t = clean(value).strip('"')
    if not t:
        fail(f"Choose the {what} file (a .csv file; type a new name to start a new {what}).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".xlsm", ".ods"):
        fail(f"{p.name} is an Excel file. Use a .csv {what} (Excel can open and save CSV).")
    if p.suffix.lower() not in (".csv", ".txt"):
        fail(f"{p.name} is not a .csv file. Give the {what} a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a {what} file.")
    if must_exist and not p.is_file():
        fail(f"There is no {what} at {p} yet. Add the first entry to start it.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def _read_text(path: Path) -> tuple[bytes, str, str]:
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path.name} is too large to be a book file.")
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    if raw[:2] == b"PK":
        fail(f"{path.name} is really an Excel file. In Excel use Save As, CSV.")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw, raw[3:].decode("utf-8", errors="replace"), "utf-8"
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw, raw.decode("utf-16", errors="replace"), "utf-16"
    try:
        return raw, raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw, raw.decode("cp1252", errors="replace"), "cp1252"


def _delimiter(first_line: str) -> str:
    d = max(",;\t", key=first_line.count)
    return d if first_line.count(d) else ","


def _table(path: Path, columns: list[str]):
    raw, body, enc = _read_text(path)
    lines = body.splitlines()
    first = next((ln for ln in lines if ln.strip()), "")
    delim = _delimiter(first)
    try:
        rows = list(csv.reader(io.StringIO(body, newline=""), delimiter=delim))
    except csv.Error as e:
        fail(f"{path.name} is not a readable CSV file ({e}).")
    h = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if h is None:
        return raw, enc, delim, rows, {}, h
    header = [key(c) for c in rows[h]]
    where = {}
    for col in columns:
        if key(col) not in header:
            fail(f"{path.name} does not look like a book made by this app: its first row has no \"{col}\" "
                 f"column. Choose the right book file, or type a new file name to start a new book. "
                 f"A book's first row is: {', '.join(columns)}.")
        where[col] = header.index(key(col))
    return raw, enc, delim, rows, where, h


def read_book(path: Path, columns: list[str], keep: tuple[str, ...] = ()) -> list[tuple[int, dict]]:
    """[(row number, {column: text})] for every non-blank row under the header. Columns in `keep` keep
    their line breaks (long texts); the others are trimmed to one line."""
    if not path.is_file():
        return []
    _, _, _, rows, where, h = _table(path, columns)
    out = []
    for i in range(h + 1 if h is not None else 0, len(rows)):
        r = rows[i]
        if not any(c.strip() for c in r):
            continue
        out.append((i + 1, {col: (cell_in(r[j]) if col in keep else cell_in(clean(r[j]))) if j < len(r) else ""
                            for col, j in where.items()}))
    return out


def at_row(n: int, fn, *args, **kw):
    """Run a check on one row of the file; a problem names the row so it can be fixed in Excel."""
    try:
        return fn(*args, **kw)
    except InputError as e:
        fail(f"Row {n} of the book: {e}")


def append_rows(path: Path, columns: list[str], new_rows: list[dict], *, refuse_duplicate: bool = True) -> int:
    """Add rows at the end of the book (created with a header if new). Never rewrites old rows.
    Returns the row number of the first new row (the header is row 1)."""
    try:
        if not path.exists():
            buf = io.StringIO()
            w = csv.writer(buf, lineterminator="\r\n")
            w.writerow(columns)
            for values in new_rows:
                w.writerow([cell_out(values.get(c, "")) for c in columns])
            with open(path, "x", encoding="utf-8-sig", newline="") as f:  # BOM: Excel shows Urdu letters
                f.write(buf.getvalue())
            return 2
        raw, enc, delim, rows, where, h = _table(path, columns)
        if enc == "utf-16":
            fail(f"{path.name} is saved as Unicode text. In Excel use Save As, CSV UTF-8, then try again.")
        width = max([len(rows[h])] + [j + 1 for j in where.values()]) if h is not None else len(columns)
        lines = []
        for values in new_rows:
            if h is None:
                lines.append([cell_out(values.get(c, "")) for c in columns])
                continue
            line = [""] * width
            for col, j in where.items():
                line[j] = cell_out(values.get(col, ""))
            lines.append(line)
        last = next((r for r in reversed(rows) if any(c.strip() for c in r)), None)

        def padded(r):
            return [clean(c) for c in r] + [""] * (width - len(r))
        if refuse_duplicate and last is not None and h is not None and rows.index(last) > h and lines \
                and padded(last) == padded(lines[0]):
            fail("This entry is exactly the same as the last row of the book, so it was not added twice. "
                 "If it really is a second entry, add a note to tell them apart.")
        nl = "\r\n" if b"\r\n" in raw or not raw else "\n"
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=delim, lineterminator=nl)
        if h is None:
            w.writerow(columns)
        w.writerows(lines)
        data = ("" if not raw or raw.endswith((b"\n", b"\r")) or h is None else nl) + buf.getvalue()
        if h is None and raw.strip():
            data = nl + data
        try:
            encoded = data.encode(enc)
        except UnicodeEncodeError:
            fail(f"{path.name} is saved in an old encoding that cannot hold these letters. "
                 "In Excel use Save As, CSV UTF-8, then try again.")
        with open(path, "ab") as f:
            f.write(encoded)
        return len(rows) + (2 if h is None else 1)
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except FileExistsError:
        fail(f"{path.name} was created by another program just now. Try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")


def add_checked(path: Path, columns: list[str], new_rows, check, *, refuse_duplicate: bool = True) -> int:
    """append_rows, then read the whole book back with `check`. If the new rows would make the book
    wrong the file is put back exactly as it was."""
    if isinstance(new_rows, dict):
        new_rows = [new_rows]
    existed = path.exists()
    size = path.stat().st_size if existed else 0
    n = append_rows(path, columns, new_rows, refuse_duplicate=refuse_duplicate)
    try:
        check(path)
    except InputError as e:
        try:
            if existed:
                with open(path, "r+b") as f:
                    f.truncate(size)
            else:
                path.unlink()
        except OSError:
            fail(f"This entry made the book wrong and could not be taken out again: {e} "
                 f"Delete the rows from row {n} in Excel.")
        fail(f"This entry was not added, because the book would then be wrong: {e}")
    return n


def find_name(wanted: str, names: dict[str, str], what: str) -> str:
    """The key of a name already in the book, with a 'did you mean' hint when it is missing."""
    k = key(wanted)
    if k in names:
        return k
    close = difflib.get_close_matches(k, list(names), n=3, cutoff=0.6)
    hint = f" Did you mean {', '.join(names[c] for c in close)}?" if close else ""
    fail(f"There is no {what} called \"{clean(wanted)}\" in this book.{hint}")


def date_range(start_text, end_text) -> tuple[date | None, date | None]:
    start = parse_date(start_text, "From date") if clean(start_text) else None
    end = parse_date(end_text, "To date") if clean(end_text) else None
    if start and end and start > end:
        fail("The From date is after the To date.")
    return start, end


def in_range(d: date, start: date | None, end: date | None) -> bool:
    return (start is None or d >= start) and (end is None or d <= end)


from smallapps_win.spec import Result

COLUMNS = ["Date", "Time", "Project", "Entry", "Minutes", "Note"]
START, STOP, LOGGED = "Start", "Stop", "Logged"
SHOW, BEGIN, END, LOG = "Show report", "Start timer", "Stop timer", "Add time by hand"
ACTIONS = [SHOW, BEGIN, END, LOG]
PERIODS = ["Today", "This week", "This month", "Last month", "All time", "From and To dates below"]
GROUPS = ["Project", "Day", "Day and project"]
MAX_SESSION = 24 * 60   # minutes; a longer timer was surely forgotten
MAX_RATE = 1_000_000    # rupees per hour


def duration(value, label: str) -> int:
    """'1:30', '1.5', '1h 30m', '90m' or '2h' -> minutes."""
    t = clean(value).lower()
    if not t:
        fail(f"Enter the {label.lower()}, e.g. 1:30 or 1.5.")
    m = re.fullmatch(r"(\d{1,2}):([0-5]\d)", t)
    if m:
        mins = int(m[1]) * 60 + int(m[2])
    else:
        m = re.fullmatch(r"(?:(\d+(?:\.\d+)?)\s*h(?:ours?|rs?)?)?\s*(?:(\d+)\s*m(?:in(?:ute)?s?)?)?", t)
        if m and (m[1] or m[2]):
            mins = round(Decimal(m[1] or "0") * 60) + int(m[2] or 0)
        else:
            h = number(t, label, minimum=0, maximum=1000)
            mins = int((Decimal(str(h)) * 60).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if mins <= 0:
        fail(f"{label} must be at least 1 minute.")
    if mins > MAX_SESSION:
        fail(f"{label} is more than 24 hours. Add each day separately.")
    return mins


def hm(minutes: int) -> str:
    """135 -> '2:15' (hours:minutes)."""
    return f"{minutes // 60}:{minutes % 60:02d}"


def rs(paisa: int) -> str:
    body = f"{paisa // 100:,}" if paisa % 100 == 0 else f"{paisa // 100:,}.{paisa % 100:02d}"
    return f"Rs {body}"


def rate_paisa(value) -> int | None:
    t = re.sub(r"^(rs\.?|pkr)\s*", "", clean(value), flags=re.IGNORECASE)
    if not t:
        return None
    r = number(t, "Rate (Rs per hour)", minimum=0, maximum=MAX_RATE)
    return int((Decimal(str(r)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def load(path: Path) -> dict:
    """Sessions [(project, start, end)], logged [(project, day, minutes)] and the running timer, if any."""
    sessions, logged, running, last = [], [], None, None
    for n, e in read_book(path, COLUMNS):
        d = at_row(n, parse_date, e["Date"], "Date")
        project = at_row(n, text, e["Project"], "Project")
        entry = key(e["Entry"])
        if entry == key(LOGGED):
            mins = at_row(n, duration, e["Minutes"] + "m" if re.fullmatch(r"\d+", e["Minutes"]) else e["Minutes"],
                          "Minutes")
            logged.append((project, d, mins, e["Note"]))
            continue
        at = datetime.combine(d, at_row(n, parse_time, e["Time"], "Time"))
        if entry == key(START):
            if running:
                fail(f"Row {n} of the book: a timer is started while {running[0]} (row {running[2]}) is still running.")
            if last and at < last:
                fail(f"Row {n} of the book: this start ({show_date(d)} {e['Time']}) is before the last stop.")
            running = (project, at, n)
        elif entry == key(STOP):
            if not running:
                fail(f"Row {n} of the book: a Stop with no timer running.")
            if key(project) != key(running[0]):
                fail(f"Row {n} of the book: stops {project}, but the running timer is {running[0]}.")
            if at < running[1]:
                fail(f"Row {n} of the book: the stop is before its start (row {running[2]}).")
            if (at - running[1]) > timedelta(minutes=MAX_SESSION):
                fail(f"Row {n} of the book: a timer of more than 24 hours. Fix the stop time in Excel.")
            sessions.append((running[0], running[1], at))
            running, last = None, at
        else:
            fail(f"Row {n} of the book: Entry should be {START}, {STOP} or {LOGGED}.")
    return {"sessions": sessions, "logged": logged, "running": running, "last": last}


def period(v: dict, today: date) -> tuple[date | None, date | None, str]:
    p = v.get("period") or PERIODS[0]
    if p == "Today":
        return today, today, "Today, " + show_date(today)
    if p == "This week":
        s = today - timedelta(days=today.weekday())
        return s, s + timedelta(days=6), f"Week of {show_date(s)} (Mon to Sun)"
    if p == "This month":
        s = today.replace(day=1)
        e = (s + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        return s, e, s.strftime("%B %Y")
    if p == "Last month":
        e = today.replace(day=1) - timedelta(days=1)
        return e.replace(day=1), e, e.strftime("%B %Y")
    if p == "All time":
        return None, None, "All time"
    if p == PERIODS[-1]:
        s, e = date_range(v.get("from"), v.get("to"))
        if not s and not e:
            fail("Type a From date, a To date or both.")
        return s, e, f"{show_date(s) if s else 'start'} to {show_date(e) if e else 'today'}"
    fail("Choose the period to show.")


def pieces(book: dict, now: datetime):
    """(project, day, minutes, entry number) for each day a session or logged entry falls on.
    A timer that runs past midnight is split between the two days (both parts keep one entry number)."""
    out = []
    spans = list(book["sessions"])
    if book["running"]:
        spans.append((book["running"][0], book["running"][1], max(now.replace(second=0, microsecond=0),
                                                                    book["running"][1])))
    for i, (project, s, e) in enumerate(spans):
        while True:
            midnight = datetime.combine(s.date() + timedelta(days=1), time())
            cut = min(e, midnight)
            out.append((project, s.date(), int((cut - s).total_seconds() // 60), i))
            if cut >= e:
                break
            s = cut
    out += [(p, d, m, len(spans) + i) for i, (p, d, m, _) in enumerate(book["logged"])]
    return out


def report(book: dict, v: dict, now: datetime) -> Result:
    today = now.date()
    start, end, label = period(v, today)
    group = v.get("group") or GROUPS[0]
    if group not in GROUPS:
        fail("Choose how to group the report.")
    rate = rate_paisa(v.get("rate"))
    totals: dict[tuple, list] = {}
    names: dict[str, str] = {}
    days = set()
    for project, d, mins, entry in pieces(book, now):
        names.setdefault(key(project), project)
        if not in_range(d, start, end):
            continue
        g = {"Project": (key(project),), "Day": (d,), "Day and project": (d, key(project))}[group]
        t = totals.setdefault(g, [0, set()])
        t[0] += mins
        t[1].add(entry)
        days.add(d)
    total = sum(t[0] for t in totals.values())
    order = sorted(totals, key=(lambda g: (-totals[g][0], g)) if group == "Project" else (lambda g: g))
    rows = []
    for g in order:
        mins, count = totals[g][0], len(totals[g][1])
        label_cols = [names[g[0]]] if group == "Project" else [show_date(g[0])] + ([names[g[1]]] if len(g) > 1 else [])
        share = f"{Decimal(mins * 100) / Decimal(total):.1f}%" if total else "0.0%"
        row = label_cols + [count, hm(mins), f"{Decimal(mins) / 60:.2f}", share]
        if rate is not None:
            row.append(rs(int((Decimal(mins * rate) / 60).quantize(Decimal("1"), rounding=ROUND_HALF_UP))))
        rows.append(row)
    cols = {"Project": ["Project"], "Day": ["Day"], "Day and project": ["Day", "Project"]}[group]
    cols += ["Entries", "Time (h:mm)", "Hours", "Share"] + (["Amount"] if rate is not None else [])
    run_ = book["running"]
    running = "none"
    if run_:
        so_far = int((max(now, run_[1]) - run_[1]).total_seconds() // 60)
        running = f"{run_[0]} since {show_date(run_[1].date())} {show_time(run_[1].time())} ({hm(so_far)} so far)"
    items = [("Total time", f"{hm(total)} ({Decimal(total) / 60:.2f} hours)"), ("Period", label),
             ("Timer running", running), ("Days with work", str(len(days)))]
    if rate is not None:
        items.append(("Amount at the rate", rs(int((Decimal(total * rate) / 60).quantize(Decimal("1"),
                                                                                         rounding=ROUND_HALF_UP)))))
    return Result(items=items, columns=cols, rows=rows,
                  note="A timer that runs past midnight is split between the two days. "
                       "A running timer counts up to now.")


def when(v: dict, now: datetime, label: str) -> datetime:
    """The moment typed in Date and At time, or now (to the minute)."""
    d = optional_date(v.get("date"), "Date", now.date())
    t = parse_time(v.get("time"), label) if clean(v.get("time")) else None
    if t is None:
        if d != now.date():
            fail(f"Give the time too ({label}) when the date is not today.")
        return now.replace(second=0, microsecond=0)
    at = datetime.combine(d, t)
    if at > now:
        fail(f"{show_date(d)} {show_time(t)} is in the future.")
    return at


def stamp(at: datetime) -> dict:
    return {"Date": show_date(at.date()), "Time": show_time(at.time())}


def new_rows(v: dict, action: str, now: datetime, book: dict) -> tuple[list[dict], str]:
    note = text(v.get("note"), "Note", required=False, max_len=200)
    running = book["running"]
    if action == LOG:
        project = text(v.get("project"), "Project", max_len=60)
        d = optional_date(v.get("date"), "Date", now.date())
        if d > now.date():
            fail(f"The date {show_date(d)} is in the future.")
        mins = duration(v.get("hours"), "Time spent")
        return [{"Date": show_date(d), "Project": project, "Entry": LOGGED, "Minutes": str(mins), "Note": note}], \
            f"Added {hm(mins)} to {project} on {show_date(d)}. "
    if action == BEGIN:
        project = text(v.get("project"), "Project", max_len=60)
        at = when(v, now, "At time")
        rows, msg = [], ""
        if running:
            if key(running[0]) == key(project):
                fail(f"The timer for {running[0]} is already running since {show_time(running[1].time())}.")
            if at < running[1]:
                fail(f"{show_time(at.time())} is before the running timer started.")
            rows.append({**stamp(at), "Project": running[0], "Entry": STOP})
            msg = f"Stopped {running[0]} ({hm(int((at - running[1]).total_seconds() // 60))}). "
        elif book["last"] and at < book["last"]:
            fail(f"{show_date(at.date())} {show_time(at.time())} is before the last timer stopped "
                 f"({show_date(book['last'].date())} {show_time(book['last'].time())}).")
        rows.append({**stamp(at), "Project": project, "Entry": START, "Note": note})
        return rows, msg + f"Started {project} at {show_time(at.time())}. "
    if not running:
        fail("No timer is running. Choose Start timer first, or Add time by hand.")
    if clean(v.get("project")) and key(v.get("project")) != key(running[0]):
        fail(f"The running timer is {running[0]}, not {clean(v.get('project'))}. Leave Project empty to stop it.")
    at = when(v, now, "At time")
    if at < running[1]:
        fail(f"{show_time(at.time())} is before the timer started ({show_time(running[1].time())}).")
    mins = int((at - running[1]).total_seconds() // 60)
    if mins > MAX_SESSION:
        fail(f"The timer for {running[0]} has run since {show_date(running[1].date())} "
             f"{show_time(running[1].time())}, more than 24 hours. Type the Date and At time when you really stopped.")
    return [{**stamp(at), "Project": running[0], "Entry": STOP, "Note": note}], \
        f"Stopped {running[0]} after {hm(mins)}. "


def run(v: dict, now: datetime) -> Result:
    action = v.get("action") or SHOW
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != BEGIN and action != LOG, what="time log")
    msg = ""
    if action != SHOW:
        rows, msg = new_rows(v, action, now, load(path))
        add_checked(path, COLUMNS, rows, load, refuse_duplicate=False)
    res = report(load(path), v, now)
    res.note = msg + res.note
    return res
