"""Bill Reminder (desktop) core: recurring bills with their due dates, kept in a CSV bill book.

A bill is added once with its usual amount, first due date and how often it repeats (monthly, every 2, 3 or 6
months, yearly or one time). Due dates keep the first due date's day of the month; the 31st becomes the last day
of shorter months. Each payment is one "Paid" row and clears the oldest unpaid due date, so a bill that was
missed twice shows both due dates as unpaid. The list puts overdue bills first, then bills due within the alert
window. Amounts are kept in whole paisa. Rows are only added at the end of the file, never changed.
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
    return t  # = + @ are fine (a note like +92 300 1234567): cell_out guards every cell on write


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
        if h is not None and len(r) > len(rows[h]):  # e.g. 8,400 typed without quotes: split into 8 and 400
            fail(f"Row {i + 1} of the book has {len(r)} values but the first row names only {len(rows[h])} columns. "
                 "A number with a comma, like 8,400, must be in quotes (\"8,400\") or written 8400; Excel's Save As "
                 "CSV does this by itself.")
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

MAX_AMOUNT = 10 ** 10    # rupees
COLUMNS = ["Date", "Bill", "Entry", "Amount", "Due date", "Repeat", "Note"]
ADDED, PAID, STOPPED = "Bill added", "Paid", "Stopped"
SHOW, ADD, PAY, STOP = "Show upcoming bills", "Add a bill", "Mark a bill paid", "Stop a bill"
ACTIONS = [SHOW, ADD, PAY, STOP]
REPEATS = {"Monthly": 1, "Every 2 months": 2, "Every 3 months (quarterly)": 3, "Every 6 months": 6, "Yearly": 12,
           "One time only": 0}


def money(value, label: str, *, required: bool = True) -> int:
    """'1,500', 'Rs 1500.5', '500/-' -> paisa as a whole number (150050), so totals never drift."""
    s = clean(value)
    s = re.sub(r"^(rs\.?|pkr)\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*/-$", "", s)
    if not s:
        if required:
            fail(f"Enter the {label.lower()}.")
        return 0
    n = number(s, label, minimum=0, maximum=MAX_AMOUNT)
    if n == 0:
        fail(f"{label} must be greater than 0.")
    d = Decimal(s.replace(",", "")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(d * 100)


def rs(paisa: int) -> str:
    sign = "-" if paisa < 0 else ""
    p = abs(int(paisa))
    body = f"{p // 100:,}" if p % 100 == 0 else f"{p // 100:,}.{p % 100:02d}"
    return f"{sign}Rs {body}"


def plain(paisa: int) -> str:
    p = abs(int(paisa))
    return str(p // 100) if p % 100 == 0 else f"{p // 100}.{p % 100:02d}"


def add_months(anchor: date, months: int) -> date:
    """The same day `months` later; the 31st becomes the last day of a shorter month (31 Jan -> 28 Feb)."""
    total = anchor.month - 1 + months
    y, m = anchor.year + total // 12, total % 12 + 1
    last = (date(y + m // 12, m % 12 + 1, 1) - timedelta(days=1)).day
    return date(y, m, min(anchor.day, last))


def repeat_of(value) -> str:
    k = key(value)
    for r in REPEATS:
        if k == key(r):
            return r
    fail(f"Repeat \"{clean(value)}\" should be one of: {', '.join(REPEATS)}.")


def due(b: dict, i: int) -> date:
    """The i-th due date of a bill (0 = the first)."""
    return add_months(b["first"], i * REPEATS[b["repeat"]])


def load(path: Path) -> dict[str, dict]:
    bills: dict[str, dict] = {}
    for n, e in read_book(path, COLUMNS):
        d = at_row(n, parse_date, e["Date"], "Date")
        name = at_row(n, text, e["Bill"], "Bill", max_len=60)
        k = key(name)
        entry = key(e["Entry"])
        if entry == key(ADDED):
            if k in bills and not bills[k]["stopped"]:
                fail(f"Row {n} of the book: the bill {name} was already added in row {bills[k]['row']}.")
            bills[k] = {"row": n, "name": name, "amount": at_row(n, money, e["Amount"], "Amount"),
                        "first": at_row(n, parse_date, e["Due date"], "Due date"),
                        "repeat": at_row(n, repeat_of, e["Repeat"]), "paid": 0, "payments": [], "stopped": None,
                        "note": e["Note"]}
            continue
        if k not in bills:
            fail(f"Row {n} of the book: {name} has no \"{ADDED}\" row before it.")
        b = bills[k]
        if b["stopped"]:
            fail(f"Row {n} of the book: {name} was stopped on {show_date(b['stopped'])}.")
        if entry == key(PAID):
            if b["repeat"] == "One time only" and b["paid"]:
                fail(f"Row {n} of the book: {name} is a one-time bill and was already paid.")
            b["payments"].append((d, at_row(n, money, e["Amount"], "Amount")))
            b["paid"] += 1
        elif entry == key(STOPPED):
            b["stopped"] = d
        else:
            fail(f"Row {n} of the book: Entry should be {ADDED}, {PAID} or {STOPPED}.")
    return bills


def state(b: dict, today: date) -> dict:
    """Next unpaid due date, how many due dates before today are unpaid, and the words for the list."""
    if b["repeat"] == "One time only" and b["paid"]:
        return {"next": None, "missed": 0, "days": None}
    nxt = due(b, b["paid"])
    missed = 0
    if nxt < today:
        if b["repeat"] == "One time only":
            missed = 1
        else:
            while due(b, b["paid"] + missed) < today and missed < 1200:
                missed += 1
    return {"next": nxt, "missed": missed, "days": (nxt - today).days}


def when(s: dict, alert: int) -> tuple[int, str]:
    if s["next"] is None:
        return 4, "Paid (one-time bill)"
    days = s["days"]
    if days < 0:
        extra = f", {s['missed']} due dates unpaid" if s["missed"] > 1 else ""
        return 0, f"OVERDUE by {-days} day{'s' if days != -1 else ''}{extra}"
    if days == 0:
        return 1, "DUE TODAY"
    if days <= alert:
        return 2, f"Due in {days} day{'s' if days != 1 else ''}"
    return 3, f"in {days} days"


def report(bills: dict, today: date, alert: int) -> Result:
    active = [b for b in bills.values() if not b["stopped"]]
    listed = []
    for b in active:
        s = state(b, today)
        g, words = when(s, alert)
        listed.append((g, s["next"] or date.max, key(b["name"]), b, s, words))
    listed.sort(key=lambda x: x[:3])
    overdue = [x for x in listed if x[0] == 0]
    soon = [x for x in listed if x[0] in (1, 2)]
    overdue_amount = sum(x[3]["amount"] * max(x[4]["missed"], 1) for x in overdue)
    soon_amount = sum(x[3]["amount"] for x in soon)
    monthly = sum((Decimal(b["amount"]) / REPEATS[b["repeat"]] for b in active if REPEATS[b["repeat"]]), Decimal(0))
    paid_month = sum(a for b in bills.values() for d, a in b["payments"] if (d.year, d.month) == (today.year, today.month))
    rows = []
    for g, _, _, b, s, words in listed:
        last = b["payments"][-1] if b["payments"] else None
        rows.append([b["name"], show_date(s["next"]) if s["next"] else "", words, rs(b["amount"]), b["repeat"],
                     f"{show_date(last[0])}, {rs(last[1])}" if last else "never", b["note"]])
    attention = len(overdue) + len(soon)
    return Result(items=[("Needs paying now", f"{attention} bill{'s' if attention != 1 else ''}" if attention
                          else "nothing due soon"),
                         ("Overdue", f"{len(overdue)} ({rs(overdue_amount)} at the usual amounts)" if overdue else "none"),
                         (f"Due in the next {alert} days", f"{len(soon)} ({rs(soon_amount)})" if soon else "none"),
                         ("Paid this month", rs(paid_month)),
                         ("All bills, per month (about)",
                          rs(int(monthly.quantize(Decimal("1"), rounding=ROUND_HALF_UP))))],
                  columns=["Bill", "Next due", "When", "Usual amount", "Repeats", "Last paid", "Note"], rows=rows,
                  note="The alerts show here each time you open the list; the app does not pop up by itself. "
                       "A payment clears the oldest unpaid due date.")


def new_row(v: dict, action: str, today: date, bills: dict) -> tuple[dict, str]:
    note = text(v.get("note"), "Note", required=False, max_len=200)
    if action == ADD:
        name = text(v.get("bill"), "Bill name", max_len=60)
        if key(name) in bills and not bills[key(name)]["stopped"]:
            fail(f"There is already a bill called {bills[key(name)]['name']}. Use another name, or stop the old one.")
        amount = money(v.get("amount"), "Amount")
        first = parse_date(v.get("due"), "First due date")
        if first < today - timedelta(days=366):
            fail("The first due date is more than a year ago. Use the next due date instead.")
        repeat = repeat_of(v.get("repeat") or "Monthly")
        return {"Date": show_date(today), "Bill": name, "Entry": ADDED, "Amount": plain(amount),
                "Due date": show_date(first), "Repeat": repeat, "Note": note}, f"Added {name}. "
    if not clean(v.get("bill")):
        fail("Type the bill's name, as in the list.")
    k = find_name(v.get("bill"), {k2: b["name"] for k2, b in bills.items() if not b["stopped"]}, "bill")
    b = bills[k]
    if action == STOP:
        return {"Date": show_date(today), "Bill": b["name"], "Entry": STOPPED, "Note": note}, \
            f"Stopped {b['name']}; its history stays in the book. "
    s = state(b, today)
    if s["next"] is None:
        fail(f"{b['name']} was a one-time bill and is already paid.")
    paid_on = optional_date(v.get("paid_on"), "Date paid", today)
    if paid_on > today:
        fail(f"The date paid {show_date(paid_on)} is in the future.")
    amount = money(v.get("amount"), "Amount paid", required=False) or b["amount"]
    return {"Date": show_date(paid_on), "Bill": b["name"], "Entry": PAID, "Amount": plain(amount),
            "Due date": show_date(s["next"]), "Note": note}, \
        f"Marked {b['name']} paid ({rs(amount)}) for the due date {show_date(s['next'])}. "


def run(v: dict, today: date) -> Result:
    action = v.get("action") or SHOW
    if action not in ACTIONS:
        fail("Choose what to do.")
    alert = int(number(clean(v.get("alert")) or "5", "Alert me this many days before", minimum=0, maximum=60,
                       integer=True))
    path = book_path(v.get("book"), must_exist=action != ADD, what="bill book")
    msg = ""
    if action != SHOW:
        row, msg = new_row(v, action, today, load(path))
        add_checked(path, COLUMNS, row, load, refuse_duplicate=False)
    bills = load(path)
    if not bills:
        fail(f"The bill book {path.name} has no bills yet. Add a bill to start it.")
    res = report(bills, today, alert)
    res.note = msg + res.note
    return res
