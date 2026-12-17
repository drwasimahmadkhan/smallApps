"""Clinic Appointment Book core: patient appointments for a small clinic, kept in a CSV book.

The book is a CSV file (Date, Time, Patient, Phone, Entry, Note) that the app adds rows to and that can also
be opened in Excel. A booking is one row (Entry "Booked"); later rows for the same patient and day change
it to Seen, No-show or Cancelled, so old rows never need editing. Times are written 24-hour (18:30) so
Excel sorts them; the app shows them as 6:30 PM.

A booking takes one slot of the chosen length. Two bookings clash when they start less than one slot apart,
so with 15-minute slots 6:00 PM and 6:15 PM are both fine but 6:00 PM and 6:10 PM are not. A booking must
start at or after opening time and end by closing time. One patient has at most one booking a day (a
cancelled booking frees the slot and the day). Seen and No-show can be marked only on or after the day, and
replace each other if marked wrongly; a cancelled booking cannot be marked seen.
"""
from __future__ import annotations

# ---------- the book file: a CSV kept by the user, also readable in Excel ----------
# (the same small helpers are used by each smallApps business book; kept in this file so the app
#  stands alone)
import csv
import difflib
import io
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from smallapps_win.spec import InputError, fail, number
from smallapps_win.files import csv_safe_cell

MAX_AMOUNT = 10 ** 12          # rupees; far above any shop's single entry
MAX_FILE = 50 * 1024 * 1024    # bytes; a book this big is not a shop's book
MAX_TEXT = 120
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
FULL_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
               "november", "december"]
CSV_TYPES = [("CSV book", "*.csv"), ("All files", "*.*")]


def clean(value) -> str:
    """Trim and collapse runs of spaces, tabs and line breaks."""
    return " ".join(str(value if value is not None else "").split())


def key(value) -> str:
    """How names are matched: 'ali  RAZA ' and 'Ali Raza' are the same person."""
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


def money(value, label: str, *, allow_zero: bool = False, required: bool = True) -> int:
    """'1,500', 'Rs 1500.5', '500/-' -> paisa as a whole number (150050), so totals never drift."""
    s = clean(value)
    s = re.sub(r"^(rs\.?|pkr)\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*/-$", "", s)  # "Rs 500/-" as written on bills
    if not s:
        if required:
            fail(f"Enter the {label.lower()}.")
        return 0
    n = number(s, label, minimum=0, maximum=MAX_AMOUNT)
    if n == 0 and not allow_zero:
        fail(f"{label} must be greater than 0.")
    d = Decimal(s.replace(",", "")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(d * 100)


def rs(paisa: int) -> str:
    """150050 -> 'Rs 1,500.50'; whole rupees are shown without paisa."""
    sign = "-" if paisa < 0 else ""
    p = abs(int(paisa))
    body = f"{p // 100:,}" if p % 100 == 0 else f"{p // 100:,}.{p % 100:02d}"
    return f"{sign}Rs {body}"


def plain(paisa: int) -> str:
    """Amount as written into the CSV (no commas, so Excel reads it as a number)."""
    p = abs(int(paisa))
    s = str(p // 100) if p % 100 == 0 else f"{p // 100}.{p % 100:02d}"
    return ("-" if paisa < 0 else "") + s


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


def book_path(value, *, must_exist: bool) -> Path:
    t = clean(value).strip('"')
    if not t:
        fail("Choose the book file (a .csv file; type a new name to start a new book).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".xlsm", ".ods"):
        fail(f"{p.name} is an Excel file. Use a .csv book (Excel can open and save CSV).")
    if p.suffix.lower() not in (".csv", ".txt"):
        fail(f"{p.name} is not a .csv file. Give the book a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a book file.")
    if must_exist and not p.is_file():
        fail(f"There is no book at {p} yet. Add the first entry to start it.")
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
    rows = list(csv.reader(io.StringIO(body), delimiter=delim))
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


def read_book(path: Path, columns: list[str]) -> list[tuple[int, dict]]:
    """[(spreadsheet row number, {column: text})] for every non-blank row under the header."""
    if not path.is_file():
        return []
    _, _, _, rows, where, h = _table(path, columns)
    out = []
    for i in range(h + 1 if h is not None else 0, len(rows)):
        r = rows[i]
        if not any(c.strip() for c in r):
            continue
        out.append((i + 1, {col: cell_in(clean(r[j])) if j < len(r) else "" for col, j in where.items()}))
    return out


def month_first_file(entries: list[tuple[int, dict]], col: str) -> bool:
    """Excel on a US-style Windows saves dates as 12/16/2026. Decide the order for the whole file."""
    day_first = month_first = False
    for n, e in entries:
        m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})", e.get(col, "").strip())
        if m:
            a, b = int(m[1]), int(m[2])
            day_first |= a > 12 >= b
            month_first |= b > 12 >= a
    if day_first and month_first:
        fail("The book's dates are in mixed order (some day first, some month first). "
             "Open it in Excel and set one date format.")
    return month_first


def at_row(n: int, fn, *args, **kw):
    """Run a check on one row of the file; a problem names the row so it can be fixed in Excel."""
    try:
        return fn(*args, **kw)
    except InputError as e:
        fail(f"Row {n} of the book: {e}")


def append_row(path: Path, columns: list[str], values: dict, *, refuse_duplicate: bool = True) -> int:
    """Add one row at the end of the book (created with a header if new). Never rewrites old rows.
    Returns the spreadsheet row number of the new row."""
    new = [cell_out(values.get(c, "")) for c in columns]
    try:
        if not path.exists():
            buf = io.StringIO()
            w = csv.writer(buf, lineterminator="\r\n")
            w.writerow(columns)
            w.writerow(new)
            with open(path, "x", encoding="utf-8-sig", newline="") as f:  # BOM: Excel shows Urdu names
                f.write(buf.getvalue())
            return 2
        raw, enc, delim, rows, where, h = _table(path, columns)
        if enc == "utf-16":
            fail(f"{path.name} is saved as Unicode text. In Excel use Save As, CSV UTF-8, then try again.")
        width = max([len(rows[h])] + [j + 1 for j in where.values()]) if h is not None else len(columns)
        line = [""] * width
        for col, j in where.items():
            line[j] = cell_out(values.get(col, ""))
        if h is None:
            line = new
        last = next((r for r in reversed(rows) if any(c.strip() for c in r)), None)
        def padded(r):
            return [clean(c) for c in r] + [""] * (width - len(r))
        if refuse_duplicate and last is not None and h is not None and rows.index(last) > h \
                and padded(last) == padded(line):
            fail("This entry is exactly the same as the last row of the book, so it was not added twice. "
                 "If it really is a second entry, add a note to tell them apart.")
        nl = "\r\n" if b"\r\n" in raw or not raw else "\n"
        buf = io.StringIO()
        csv.writer(buf, delimiter=delim, lineterminator=nl).writerow(line)
        data = ("" if not raw or raw.endswith((b"\n", b"\r")) else nl) + buf.getvalue()
        if h is None:
            data = (csv_line(columns, delim, nl)) + data.lstrip("\r\n")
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


def add_checked(path: Path, columns: list[str], values: dict, check, *, refuse_duplicate: bool = True) -> int:
    """append_row, then read the whole book back with `check`. If the new row would make the book
    wrong (say, a back-dated entry that breaks a later one) the file is put back exactly as it was."""
    existed = path.exists()
    size = path.stat().st_size if existed else 0
    n = append_row(path, columns, values, refuse_duplicate=refuse_duplicate)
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
                 f"Delete row {n} in Excel.")
        fail(f"This entry was not added, because the book would then be wrong: {e}")
    return n


def csv_line(values: list[str], delim: str = ",", nl: str = "\r\n") -> str:
    buf = io.StringIO()
    csv.writer(buf, delimiter=delim, lineterminator=nl).writerow(values)
    return buf.getvalue()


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

COLUMNS = ["Date", "Time", "Patient", "Phone", "Entry", "Note"]
BOOKED, SEEN, NO_SHOW, CANCELLED = "Booked", "Seen", "No-show", "Cancelled"
_WORDS = {BOOKED: {"booked", "book", "appointment"}, SEEN: {"seen", "done", "checked", "visited"},
          NO_SHOW: {"no-show", "no show", "noshow", "missed", "absent"}, CANCELLED: {"cancelled", "canceled", "cancel"}}
DAY, BOOK, MARK_SEEN, MARK_NO_SHOW, CANCEL, PATIENT = ("Day's appointments", "Book an appointment", "Mark seen",
                                                      "Mark no-show", "Cancel an appointment", "Patient history")
ACTIONS = [DAY, BOOK, MARK_SEEN, MARK_NO_SHOW, CANCEL, PATIENT]
_STATUS_OF_ACTION = {MARK_SEEN: SEEN, MARK_NO_SHOW: NO_SHOW, CANCEL: CANCELLED}
MAX_FREE_SHOWN = 40


def entry_kind(value) -> str:
    k = key(value)
    for kind, words in _WORDS.items():
        if k in words:
            return kind
    fail(f"Entry \"{clean(value)}\" should be Booked, Seen, No-show or Cancelled.")


def parse_time(value, label: str = "Time") -> int:
    """'18:30', '6:30 pm', '6.30pm', '6 PM', '0930' -> minutes after midnight."""
    t = clean(value).lower().replace(" ", "")
    if not t:
        fail(f"Enter the {label.lower()}, e.g. 6:30 PM.")
    m = re.fullmatch(r"(\d{1,2})(?:[:.](\d{2}))?(am|pm|a\.m\.|p\.m\.)?", t) or re.fullmatch(r"(\d{2})(\d{2})()", t)
    if not m:
        fail(f"{label} \"{clean(value)}\" is not a time. Write it like 6:30 PM or 18:30.")
    h, mi, ap = int(m[1]), int(m[2] or 0), (m[3] or "").replace(".", "")
    if mi > 59 or (ap and not 1 <= h <= 12) or h > 23:
        fail(f"{label} \"{clean(value)}\" is not a time of day.")
    if ap == "pm" and h != 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    return h * 60 + mi


def hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def show_time(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def phone(value) -> str:
    t = clean(value)
    if t and not re.fullmatch(r"\+?\d{7,15}", re.sub(r"[\s\-().]", "", t)):
        fail(f"Phone \"{t}\" is not a phone number. Write it like 0300-1234567.")
    return t


def load(path: Path) -> list[dict]:
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    out = []
    for n, e in rows:
        kind = at_row(n, entry_kind, e["Entry"])
        out.append({"row": n, "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf),
                    "time": at_row(n, parse_time, e["Time"]) if kind == BOOKED or clean(e["Time"]) else None,
                    "patient": at_row(n, text, e["Patient"], "Patient"), "phone": at_row(n, phone, e["Phone"]),
                    "kind": kind, "note": e["Note"]})
    out.sort(key=lambda x: (x["date"], x["row"]))
    replay(out)
    return out


def replay(entries: list[dict]) -> list[dict]:
    """Every appointment with its current status, checked: [{date, time, patient, phone, status, ...}]."""
    appts: list[dict] = []
    for e in entries:
        mine = [a for a in appts if a["date"] == e["date"] and key(a["patient"]) == key(e["patient"])
                and a["status"] != CANCELLED]
        if e["kind"] == BOOKED:
            if mine:
                fail(f"Row {e['row']} of the book: {e['patient']} already has an appointment on "
                     f"{show_date(e['date'])} at {show_time(mine[0]['time'])}.")
            appts.append({"date": e["date"], "time": e["time"], "patient": e["patient"], "phone": e["phone"],
                          "status": BOOKED, "note": e["note"], "row": e["row"]})
            continue
        if e["time"] is not None:
            mine = [a for a in mine if a["time"] == e["time"]]
        if not mine:
            fail(f"Row {e['row']} of the book: {e['patient']} has no appointment on {show_date(e['date'])} "
                 f"to mark {e['kind']}.")
        a = mine[0]
        if e["kind"] == CANCELLED and a["status"] != BOOKED:
            fail(f"Row {e['row']} of the book: the appointment was already marked {a['status']}, so it cannot be "
                 "cancelled.")
        a["status"] = e["kind"]
        if e["note"]:
            a["note"] = e["note"]
    return appts


def hours(v: dict) -> tuple[int, int, int]:
    opens = parse_time(clean(v.get("opens")) or "17:00", "Opening time")
    closes = parse_time(clean(v.get("closes")) or "21:00", "Closing time")
    slot = int(number(clean(v.get("slot")) or "15", "Slot length (minutes)", minimum=5, maximum=240, integer=True))
    if closes <= opens:
        fail("Closing time must be after opening time (for a clinic open past midnight, use 23:59).")
    if closes - opens < slot:
        fail("The clinic is open for less than one slot.")
    return opens, closes, slot


def free_slots(appts: list[dict], d: date, opens: int, closes: int, slot: int) -> list[int]:
    taken = [a["time"] for a in appts if a["date"] == d and a["status"] != CANCELLED]
    return [t for t in range(opens, closes - slot + 1, slot) if all(abs(t - b) >= slot for b in taken)]


def day_view(appts: list[dict], d: date, opens: int, closes: int, slot: int, today: date) -> Result:
    mine = sorted((a for a in appts if a["date"] == d), key=lambda a: (a["time"], a["row"]))
    free = free_slots(appts, d, opens, closes, slot)
    count = {s: sum(a["status"] == s for a in mine) for s in (BOOKED, SEEN, NO_SHOW, CANCELLED)}
    when = "today" if d == today else d.strftime("%A")
    free_text = ", ".join(show_time(t) for t in free[:MAX_FREE_SHOWN]) + (" ..." if len(free) > MAX_FREE_SHOWN else "")
    return Result(items=[("Day", f"{show_date(d)} ({when})"),
                         ("Appointments", f"{len(mine) - count[CANCELLED]} ({count[SEEN]} seen, {count[NO_SHOW]} no-show, "
                                          f"{count[BOOKED]} waiting)"),
                         ("Cancelled", str(count[CANCELLED])),
                         (f"Free {slot}-minute slots", f"{len(free)}: {free_text}" if free else "none")],
                  columns=["Time", "Patient", "Phone", "Status", "Note"],
                  rows=[[show_time(a["time"]), a["patient"], a["phone"], a["status"], a["note"]] for a in mine],
                  note=f"Clinic hours {show_time(opens)} to {show_time(closes)}.")


def patient_view(appts: list[dict], who: str, today: date) -> Result:
    names = {key(a["patient"]): a["patient"] for a in appts}
    digits = re.sub(r"\D", "", who)
    if len(digits) >= 7 and key(who) not in names:  # looked up by phone
        hits = {key(a["patient"]) for a in appts if a["phone"] and re.sub(r"\D", "", a["phone"])[-10:] == digits[-10:]}
        if not hits:
            fail(f"No patient has the phone number {clean(who)}.")
        ks = hits
    else:
        ks = {find_name(who, names, "patient")}
    mine = sorted((a for a in appts if key(a["patient"]) in ks), key=lambda a: (a["date"], a["time"]))
    upcoming = [a for a in mine if a["date"] >= today and a["status"] == BOOKED]
    nxt = f"{show_date(upcoming[0]['date'])} at {show_time(upcoming[0]['time'])}" if upcoming else "none booked"
    return Result(items=[("Patient", ", ".join(sorted({a["patient"] for a in mine}))),
                         ("Visits seen", str(sum(a["status"] == SEEN for a in mine))),
                         ("No-shows", str(sum(a["status"] == NO_SHOW for a in mine))),
                         ("Next appointment", nxt)],
                  columns=["Date", "Time", "Status", "Phone", "Note"],
                  rows=[[show_date(a["date"]), show_time(a["time"]), a["status"], a["phone"], a["note"]] for a in mine])


def add(path: Path, appts: list[dict], v: dict, action: str, d: date, today: date, opens: int, closes: int,
        slot: int) -> str:
    who = text(v.get("patient"), "Patient name")
    note = text(v.get("note"), "Note", required=False)
    if action == BOOK:
        if d < today:
            fail(f"{show_date(d)} has already passed. Book today or a later day.")
        t = parse_time(v.get("time"))
        if t < opens or t + slot > closes:
            fail(f"{show_time(t)} is outside clinic hours: a {slot}-minute appointment must fit between "
                 f"{show_time(opens)} and {show_time(closes)}.")
        mine = [a for a in appts if a["date"] == d and key(a["patient"]) == key(who) and a["status"] != CANCELLED]
        if mine:
            fail(f"{mine[0]['patient']} already has an appointment on {show_date(d)} at {show_time(mine[0]['time'])}.")
        clash = [a for a in appts if a["date"] == d and a["status"] != CANCELLED and abs(a["time"] - t) < slot]
        if clash:
            free = [f for f in free_slots(appts, d, opens, closes, slot) if f >= t] or free_slots(appts, d, opens, closes, slot)
            hint = f" The nearest free slot is {show_time(free[0])}." if free else " The day is full."
            fail(f"{show_time(t)} clashes with {clash[0]['patient']} at {show_time(clash[0]['time'])}.{hint}")
        row = {"Date": show_date(d), "Time": hhmm(t), "Patient": who, "Phone": phone(v.get("phone")), "Entry": BOOKED,
               "Note": note}
        msg = f"{who} booked for {show_date(d)} at {show_time(t)}."
    else:
        status = _STATUS_OF_ACTION[action]
        if status != CANCELLED and d > today:
            fail(f"{show_date(d)} has not come yet; mark {status} on or after the day.")
        mine = [a for a in appts if a["date"] == d and key(a["patient"]) == key(who) and a["status"] != CANCELLED]
        if not mine:
            that_day = {key(a["patient"]): a["patient"] for a in appts if a["date"] == d and a["status"] != CANCELLED}
            if not that_day:
                fail(f"There are no appointments on {show_date(d)}.")
            find_name(who, that_day, f"patient booked on {show_date(d)}")
        a = mine[0]
        if a["status"] == status:
            fail(f"{a['patient']}'s appointment is already marked {status}.")
        if status == CANCELLED and a["status"] != BOOKED:
            fail(f"{a['patient']}'s appointment is already marked {a['status']}, so it cannot be cancelled.")
        row = {"Date": show_date(d), "Time": hhmm(a["time"]), "Patient": a["patient"], "Phone": "", "Entry": status,
               "Note": note}
        msg = f"{a['patient']} ({show_time(a['time'])}) marked {status}."
    n = add_checked(path, COLUMNS, row, load)
    return f"Row {n}: {msg} "


def run(v: dict, today: date) -> Result:
    action = v.get("action") or DAY
    if action not in ACTIONS:
        fail("Choose what to do.")
    opens, closes, slot = hours(v)
    path = book_path(v.get("book"), must_exist=action != BOOK)
    appts = replay(load(path))
    if action == PATIENT:
        who = clean(v.get("patient"))
        if not who:
            fail("Type the patient's name or phone number.")
        if not appts:
            fail(f"The book {path.name} has no appointments yet.")
        return patient_view(appts, who, today)
    d = optional_date(v.get("date"), "Date", today)
    msg = ""
    if action != DAY:
        msg = add(path, appts, v, action, d, today, opens, closes, slot)
        appts = replay(load(path))
    res = day_view(appts, d, opens, closes, slot, today)
    res.note = msg + res.note
    return res
