"""Attendance Register core: daily attendance for a class or a team, kept in a CSV register.

The register is a CSV file (Date, Name, Status, Note) with one row per person per day, which the app adds
rows to and which can also be opened in Excel. Marking a day writes a row for everyone in the class: the
people listed as absent, on leave or late get that status and everyone else is Present. Who is in the class
on a day = the people marked on the last day marked before it, plus anyone added, minus anyone removed (the
first day's list is the "Add to class" box). A correction is a new row for the same person and day; when a
person has two rows for one day, the later row counts, so old rows never need to be edited.

Attendance % = (days Present + days Late) / days marked x 100, rounded half up to one decimal. Leave is
shown separately and counts as a day not attended, as in most school registers.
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
from decimal import Decimal as _D

from smallapps_win.spec import Result

COLUMNS = ["Date", "Name", "Status", "Note"]
PRESENT, ABSENT, LEAVE, LATE = "Present", "Absent", "Leave", "Late"
STATUSES = [PRESENT, ABSENT, LEAVE, LATE]
_WORDS = {PRESENT: {"present", "p", "yes", "haazir", "hazir"}, ABSENT: {"absent", "a", "no", "ghair haazir"},
          LEAVE: {"leave", "on leave", "lv", "chutti", "chhutti", "excused"}, LATE: {"late", "lt"}}
MARK, FIX, REPORT, DAY = "Mark a day", "Correct one entry", "Report (all or one person)", "One day's list"
ACTIONS = [MARK, FIX, REPORT, DAY]
MAX_PEOPLE = 500
MAX_NAME = 60


def status_of(value) -> str:
    k = key(value)
    for s, words in _WORDS.items():
        if k in words:
            return s
    fail(f"Status \"{clean(value)}\" should be Present, Absent, Leave or Late.")


def person(value, label: str = "Name") -> str:
    t = text(value, label, max_len=MAX_NAME)
    if any(c in t for c in ",;"):
        fail(f"{label} \"{t}\" cannot contain a comma or ';' (they separate names in the lists).")
    return t


def name_list(value, label: str) -> list[str]:
    """'Ali, Sara' or one name per line -> ['Ali', 'Sara'] (empty parts and repeats dropped)."""
    out, seen = [], set()
    for part in re.split(r"[,;\n]+", str(value or "")):
        if clean(part):
            n = person(part, f"A name in {label}")
            if key(n) not in seen:
                seen.add(key(n))
                out.append(n)
    if len(out) > MAX_PEOPLE:
        fail(f"{label} has more than {MAX_PEOPLE} names.")
    return out


def load(path: Path) -> list[dict]:
    """Every row of the register, checked, in date order (rows of one day keep their file order)."""
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    out = [{"row": n, "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf),
            "name": at_row(n, person, e["Name"]), "status": at_row(n, status_of, e["Status"]), "note": e["Note"]}
           for n, e in rows]
    out.sort(key=lambda x: (x["date"], x["row"]))
    return out


def days(entries: list[dict]) -> dict[date, dict[str, dict]]:
    """{date: {name key: the entry that counts}}; a later row for the same person and day replaces the earlier."""
    out: dict[date, dict[str, dict]] = {}
    for e in entries:
        out.setdefault(e["date"], {})[key(e["name"])] = e
    return out


def class_on(by_day: dict, d: date) -> dict[str, str]:
    """{key: name} of the people marked on the last day marked before d."""
    before = [x for x in by_day if x < d]
    if not before:
        return {}
    return {k: e["name"] for k, e in by_day[max(before)].items()}


def add_many(path: Path, rows: list[dict], check) -> int:
    """Append several rows, then read the register back with `check`; any problem puts the file back exactly
    as it was. Returns the spreadsheet row number of the first new row."""
    existed = path.exists()
    size = path.stat().st_size if existed else 0
    first = None
    try:
        for r in rows:
            n = append_row(path, COLUMNS, r, refuse_duplicate=False)
            first = first or n
        check(path)
    except InputError as e:
        try:
            if existed:
                with open(path, "r+b") as f:
                    f.truncate(size)
            elif path.exists():
                path.unlink()
        except OSError:
            fail(f"The day could not be added and the register could not be put back: {e} "
                 f"Delete the rows from row {first} on in Excel.")
        raise
    return first


def pct(part: int, whole: int) -> str:
    if not whole:
        return "-"
    return f"{(_D(part) * 100 / _D(whole)).quantize(_D('0.1'), rounding=ROUND_HALF_UP)}%"


def mark_day(path: Path, entries: list[dict], v: dict, d: date) -> Result:
    by_day = days(entries)
    if d in by_day:
        fail(f"{show_date(d)} is already marked ({len(by_day[d])} people). To change one person, "
             f"choose \"{FIX}\".")
    group = class_on(by_day, d)
    for n in name_list(v.get("add_names"), "Add to class"):
        group.setdefault(key(n), n)
    for n in name_list(v.get("remove_names"), "Remove from class"):
        k = find_name(n, group, "person in the class")
        del group[k]
    if not group:
        fail("There is nobody in the class yet. Type the names in \"Add to class\" (one per line or with commas).")
    if len(group) > MAX_PEOPLE:
        fail(f"A class or team here can have up to {MAX_PEOPLE} people.")
    status = {k: PRESENT for k in group}
    for label, st, field in (("Absent", ABSENT, "absent"), ("On leave", LEAVE, "leave"), ("Late", LATE, "late")):
        for n in name_list(v.get(field), label):
            k = find_name(n, group, "person in the class")
            if status[k] != PRESENT:
                fail(f"{group[k]} is in two lists ({status[k]} and {st}). Put each person in one list only.")
            status[k] = st
    note = text(v.get("note"), "Note", required=False)
    order = sorted(group, key=lambda k: (key(group[k]), group[k]))
    new = [{"Date": show_date(d), "Name": group[k], "Status": status[k], "Note": note} for k in order]
    first = add_many(path, new, load)
    count = {s: sum(1 for k in order if status[k] == s) for s in STATUSES}
    attended = count[PRESENT] + count[LATE]
    away = [[group[k], status[k]] for k in order if status[k] != PRESENT]
    return Result(items=[("Day marked", f"{show_date(d)} ({d.strftime('%A')})"),
                         ("Present", str(count[PRESENT])), ("Late", str(count[LATE])), ("On leave", str(count[LEAVE])),
                         ("Absent", str(count[ABSENT])), ("Attendance", f"{attended} of {len(order)} ({pct(attended, len(order))})")],
                  columns=["Name", "Status"], rows=away or [["Everyone", PRESENT]],
                  note=f"Added rows {first} to {first + len(new) - 1} of the register.")


def correct(path: Path, entries: list[dict], v: dict, d: date) -> Result:
    by_day = days(entries)
    if d not in by_day:
        fail(f"{show_date(d)} has not been marked yet. Choose \"{MARK}\" to mark the whole day.")
    everyone = {}
    for e in entries:
        everyone.setdefault(key(e["name"]), e["name"])
    k = find_name(person(v.get("name")), everyone, "person")
    st = status_of(v.get("status"))
    old = by_day[d].get(k)
    if old and old["status"] == st:
        fail(f"{everyone[k]} is already marked {st} on {show_date(d)}.")
    row = {"Date": show_date(d), "Name": everyone[k], "Status": st,
           "Note": text(v.get("note"), "Note", required=False) or "correction"}
    n = add_many(path, [row], load)
    was = old["status"] if old else "not marked"
    return Result(items=[("Changed", f"{everyone[k]} on {show_date(d)}"), ("Was", was), ("Now", st),
                         ("Register row", str(n))],
                  note="The earlier row stays in the file; the later row for the same day is the one that counts.")


def tally(day_entries: list[dict]) -> dict:
    c = {s: 0 for s in STATUSES}
    for e in day_entries:
        c[e["status"]] += 1
    c["days"] = len(day_entries)
    c["attended"] = c[PRESENT] + c[LATE]
    return c


def report(entries: list[dict], v: dict) -> Result:
    start, end = date_range(v.get("start"), v.get("end"))
    by_day = {d: x for d, x in days(entries).items() if in_range(d, start, end)}
    if not by_day:
        fail("No days are marked between those dates.")
    below_t = clean(v.get("below"))
    below = number(below_t, "Below attendance (%)", minimum=0, maximum=100) if below_t else None
    per: dict[str, list[dict]] = {}
    names: dict[str, str] = {}
    for d in sorted(by_day):
        for k, e in by_day[d].items():
            per.setdefault(k, []).append(e)
            names[k] = e["name"]
    span = f"{show_date(min(by_day))} to {show_date(max(by_day))}"
    who = clean(v.get("name"))
    if who:
        k = find_name(who, names, "person")
        es = per[k]
        c = tally(es)
        run = 0
        for e in reversed(es):
            if e["status"] != ABSENT:
                break
            run += 1
        return Result(items=[(names[k], f"{c['attended']} of {c['days']} days ({pct(c['attended'], c['days'])})"),
                             ("Present", str(c[PRESENT])), ("Late", str(c[LATE])), ("On leave", str(c[LEAVE])),
                             ("Absent", str(c[ABSENT])),
                             ("Absent in a row now", f"{run} day(s) up to {show_date(es[-1]['date'])}" if run else "no")],
                      columns=["Date", "Day", "Status", "Note"],
                      rows=[[show_date(e["date"]), e["date"].strftime("%a"), e["status"], e["note"]] for e in es],
                      note=f"Days marked for this person from {span}.")
    table = []
    total_att = total_days = 0
    for k, es in per.items():
        c = tally(es)
        total_att += c["attended"]
        total_days += c["days"]
        # compare the percentage as shown (one decimal), so a row shown as 66.7% is never "below 66.7%"
        share = (_D(c["attended"]) * 100 / _D(c["days"])).quantize(_D("0.1"), rounding=ROUND_HALF_UP)
        if below is not None and share >= _D(repr(below)):
            continue
        table.append((share, key(names[k]), [names[k], c["days"], c[PRESENT], c[LATE], c[LEAVE], c[ABSENT],
                                             pct(c["attended"], c["days"])]))
    table.sort(key=lambda t: (t[0], t[1]))
    note = "Lowest attendance first. Attendance % = (Present + Late) / days marked; leave counts as a day not attended."
    if below is not None:
        note = f"Only people below {below:g}%. " + note
    return Result(items=[("Days marked", f"{len(by_day)} ({span})"), ("People", str(len(per))),
                         ("Average attendance", pct(total_att, total_days)),
                         ("Below the limit" if below is not None else "Shown", str(len(table)))],
                  columns=["Name", "Days marked", "Present", "Late", "Leave", "Absent", "Attendance %"],
                  rows=[t[2] for t in table], note=note)


def day_list(entries: list[dict], d: date) -> Result:
    by_day = days(entries)
    if d not in by_day:
        marked = sorted(by_day)
        last = f" The last day marked is {show_date(marked[-1])}." if marked else ""
        fail(f"{show_date(d)} is not marked.{last}")
    es = sorted(by_day[d].values(), key=lambda e: (key(e["name"]), e["name"]))
    c = tally(es)
    return Result(items=[("Day", f"{show_date(d)} ({d.strftime('%A')})"), ("Present", str(c[PRESENT])),
                         ("Late", str(c[LATE])), ("On leave", str(c[LEAVE])), ("Absent", str(c[ABSENT])),
                         ("Attendance", f"{c['attended']} of {c['days']} ({pct(c['attended'], c['days'])})")],
                  columns=["Name", "Status", "Note"], rows=[[e["name"], e["status"], e["note"]] for e in es])


def run(v: dict, today: date) -> Result:
    action = v.get("action") or REPORT
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != MARK)
    entries = load(path)
    if action != MARK and not entries:
        fail(f"The register {path.name} has no days marked yet.")
    if action == REPORT:
        return report(entries, v)
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    if action == MARK:
        return mark_day(path, entries, v, d)
    if action == FIX:
        return correct(path, entries, v, d)
    return day_list(entries, d)
