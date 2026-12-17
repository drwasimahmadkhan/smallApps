"""To-Do Desktop core: a simple task list with due dates, repeats and reminders, kept in a CSV file.

Every change is one new row at the end of the file (Added, Done, Moved, Removed), so nothing typed is ever
lost and the list can be opened in Excel. The open list is rebuilt by reading the rows in order. A repeating
task that is marked done moves to its first date after both its due date and the day it was done (missed
days are not piled up). "Remind me N days before" puts a task in the reminder group from N days before its
due date; the reminders are shown when the list is opened (the app does not pop up by itself).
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

COLUMNS = ["Date", "Task", "Entry", "Due", "Time", "Repeat", "Remind", "Priority", "Note"]
ADDED, DONE, MOVED, REMOVED = "Added", "Done", "Moved", "Removed"
SHOW, ADD, MARK, MOVE, REMOVE = "Show my tasks", "Add a task", "Mark done", "Move to a new date", "Remove a task"
ACTIONS = [SHOW, ADD, MARK, MOVE, REMOVE]
ONCE, DAILY, WEEKLY, MONTHLY, YEARLY = "Does not repeat", "Daily", "Weekly", "Monthly", "Yearly"
REPEATS = [ONCE, DAILY, WEEKLY, MONTHLY, YEARLY]
PRIORITIES = ["High", "Normal", "Low"]
MAX_REMIND = 365


def choice(value, options: list[str], label: str, default: str) -> str:
    k = key(value)
    if not k:
        return default
    for o in options:
        if k == key(o):
            return o
    fail(f"{label} \"{clean(value)}\" should be one of: {', '.join(options)}.")


def due_date(value, label: str, today: date) -> date | None:
    """A date, or the words today / tomorrow. Empty means no due date."""
    k = key(value)
    if not k:
        return None
    if k == "today":
        return today
    if k == "tomorrow":
        return today + timedelta(days=1)
    return parse_date(value, label)


def add_months(anchor: date, months: int) -> date:
    """The same day `months` later; the 31st becomes the last day of a shorter month (31 Jan -> 28 Feb)."""
    total = anchor.month - 1 + months
    y, m = anchor.year + total // 12, total % 12 + 1
    last = (date(y + m // 12, m % 12 + 1, 1) - timedelta(days=1)).day
    return date(y, m, min(anchor.day, last))


def occurrence(task: dict, k: int) -> date:
    a, r = task["anchor"], task["repeat"]
    if r == DAILY:
        return a + timedelta(days=k)
    if r == WEEKLY:
        return a + timedelta(days=7 * k)
    if r == MONTHLY:
        return add_months(a, k)
    return add_months(a, 12 * k)  # yearly: 29 Feb becomes 28 Feb in other years


def next_after(task: dict, after: date) -> None:
    """Move a repeating task to its first date after `after` (missed dates are not piled up)."""
    while task["due"] <= after:
        task["k"] += 1
        task["due"] = occurrence(task, task["k"])
        if task["due"].year > 2100:
            fail(f"\"{task['name']}\" would repeat past the year 2100.")


def load(path: Path) -> dict:
    """{'open': {key: task}, 'closed': [task, ...]} from the rows of the book, in file order."""
    open_: dict[str, dict] = {}
    closed: list[dict] = []
    for n, e in read_book(path, COLUMNS):
        d = at_row(n, parse_date, e["Date"], "Date")
        name = at_row(n, text, e["Task"], "Task")
        k = key(name)
        entry = key(e["Entry"])
        due = at_row(n, parse_date, e["Due"], "Due") if e["Due"] else None
        tm = at_row(n, parse_time, e["Time"], "Time") if e["Time"] else None
        if entry == key(ADDED):
            if k in open_:
                fail(f"Row {n} of the book: \"{name}\" was already added in row {open_[k]['row']} and is not done yet.")
            repeat = at_row(n, choice, e["Repeat"], REPEATS, "Repeat", ONCE)
            if repeat != ONCE and due is None:
                fail(f"Row {n} of the book: a repeating task needs a due date.")
            remind = int(at_row(n, number, e["Remind"] or "0", "Remind", minimum=0, maximum=MAX_REMIND, integer=True))
            open_[k] = {"row": n, "name": name, "added": d, "due": due, "time": tm, "repeat": repeat, "anchor": due,
                        "k": 0, "remind": remind, "priority": at_row(n, choice, e["Priority"], PRIORITIES, "Priority",
                                                                     "Normal"),
                        "note": e["Note"], "done": 0}
            continue
        if k not in open_:
            fail(f"Row {n} of the book: there is no open task called \"{name}\" for this {e['Entry'] or 'entry'}.")
        t = open_[k]
        if entry == key(DONE):
            t["done"] += 1
            t["last_done"] = d
            if t["repeat"] == ONCE:
                t["closed"], t["how"] = d, DONE
                closed.append(open_.pop(k))
            else:
                next_after(t, max(t["due"], d))
        elif entry == key(MOVED):
            if due is None:
                fail(f"Row {n} of the book: a Moved row needs the new due date.")
            t["due"] = t["anchor"] = due
            t["k"] = 0
            if e["Time"]:
                t["time"] = tm
        elif entry == key(REMOVED):
            t["closed"], t["how"] = d, REMOVED
            closed.append(open_.pop(k))
        else:
            fail(f"Row {n} of the book: Entry should be {ADDED}, {DONE}, {MOVED} or {REMOVED}.")
    return {"open": open_, "closed": closed}


def status(t: dict, now: datetime) -> tuple[int, int, str]:
    """(group, days left, words): group 0 overdue, 1 due today, 2 reminder on, 3 later, 4 no due date."""
    today = now.date()
    if t["due"] is None:
        return 4, 0, "No due date"
    days = (t["due"] - today).days
    if days < 0:
        return 0, days, f"Overdue by {-days} day{'s' if days != -1 else ''}"
    if days == 0:
        if t["time"] and now.time() >= t["time"]:
            return 0, 0, f"Overdue (was due at {show_time(t['time'])})"
        return 1, 0, "Due today" + (f" at {show_time(t['time'])}" if t["time"] else "")
    when = "tomorrow" if days == 1 else f"in {days} days"
    if days <= t["remind"]:
        return 2, days, f"Reminder: due {when}"
    return 3, days, f"Due {when}"


def find_open(tasks: dict, wanted) -> dict:
    if not clean(wanted):
        fail("Type the task's name (as shown in the list).")
    return tasks["open"][find_name(wanted, {k: t["name"] for k, t in tasks["open"].items()}, "open task")]


def new_rows(v: dict, action: str, now: datetime, tasks: dict) -> dict:
    today = now.date()
    stamp = show_date(today)
    if action == ADD:
        name = text(v.get("task"), "Task")
        if key(name) in tasks["open"]:
            fail(f"\"{name}\" is already on your list and not done yet. Give the new task another name.")
        due = due_date(v.get("due"), "Due date", today)
        tm = parse_time(v.get("time"), "Time") if clean(v.get("time")) else None
        repeat = choice(v.get("repeat"), REPEATS, "Repeat", ONCE)
        if due is None and (tm or repeat != ONCE):
            fail("Give a due date for a task with a time or one that repeats.")
        if due is not None and due < today:
            fail(f"The due date {show_date(due)} has already passed. Use today or a later date.")
        remind = int(number(clean(v.get("remind")) or "0", "Remind me (days before)", minimum=0, maximum=MAX_REMIND,
                            integer=True))
        if due is None:
            remind = 0  # "remind me N days before" only means something with a due date
        return {"Date": stamp, "Task": name, "Entry": ADDED, "Due": show_date(due) if due else "",
                "Time": show_time(tm) if tm else "", "Repeat": repeat, "Remind": str(remind),
                "Priority": choice(v.get("priority"), PRIORITIES, "Priority", "Normal"),
                "Note": text(v.get("note"), "Note", required=False, max_len=300)}
    t = find_open(tasks, v.get("task"))
    row = {"Date": stamp, "Task": t["name"], "Note": text(v.get("note"), "Note", required=False, max_len=300)}
    if action == MARK:
        row.update(Entry=DONE, Due=show_date(t["due"]) if t["due"] else "")
    elif action == MOVE:
        due = due_date(v.get("due"), "New due date", today)
        if due is None:
            fail("Type the new due date (or today / tomorrow).")
        if due < today:
            fail(f"The new due date {show_date(due)} has already passed.")
        tm = parse_time(v.get("time"), "Time") if clean(v.get("time")) else None
        row.update(Entry=MOVED, Due=show_date(due), Time=show_time(tm) if tm else "")
    else:
        row.update(Entry=REMOVED)
    return row


def report(tasks: dict, now: datetime) -> Result:
    today = now.date()
    rank = {p: i for i, p in enumerate(PRIORITIES)}
    listed = []
    for t in tasks["open"].values():
        g, days, words = status(t, now)
        listed.append(((g, t["due"] or date.max, rank[t["priority"]], t["row"]), g, t, words))
    listed.sort(key=lambda x: x[0])
    groups = [x[1] for x in listed]
    rows = [[t["name"], show_date(t["due"]) if t["due"] else "", show_time(t["time"]) if t["time"] else "", words,
             "" if t["repeat"] == ONCE else t["repeat"], t["priority"], t["note"]] for _, _, t, words in listed]
    week = [t for t in tasks["closed"] if t["how"] == DONE and (today - t["closed"]).days < 7]
    repeats_done = sum(1 for t in tasks["open"].values() if t.get("last_done") and (today - t["last_done"]).days < 7)
    alert = groups.count(0) + groups.count(1) + groups.count(2)
    first = "Nothing needs you now" if not alert else f"{alert} task{'s' if alert != 1 else ''} need{'s' if alert == 1 else ''} you now"
    return Result(items=[("Today", first), ("Overdue", str(groups.count(0))), ("Due today", str(groups.count(1))),
                         ("Reminders (due soon)", str(groups.count(2))), ("Open tasks", str(len(listed))),
                         ("Done in the last 7 days", str(len(week) + repeats_done))],
                  columns=["Task", "Due", "Time", "When", "Repeats", "Priority", "Note"], rows=rows,
                  note="Reminders show here each time you open the list; this app does not pop up by itself.")


def run(v: dict, now: datetime) -> Result:
    action = v.get("action") or SHOW
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != ADD, what="task list")
    done = ""
    if action != SHOW:
        tasks = load(path)
        row = new_rows(v, action, now, tasks)
        add_checked(path, COLUMNS, row, load, refuse_duplicate=False)
        after = load(path)
        if action == MARK:
            t = after["open"].get(key(row["Task"]))
            done = f"Done: {row['Task']}." + (f" Next due {show_date(t['due'])}." if t else "") + " "
        else:
            done = {ADD: "Added", MOVE: "Moved", REMOVE: "Removed"}[action] + f": {row['Task']}. "
    tasks = load(path)
    res = report(tasks, now)
    res.note = done + res.note
    return res
