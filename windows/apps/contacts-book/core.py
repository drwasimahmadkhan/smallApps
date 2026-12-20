"""Contacts Book core: an offline address book kept in a CSV file, with search, birthdays and vCard export.

The book is a CSV file (Changed, Name, Phone, Phone 2, Email, Address, City, Group, Birthday, Note, Status)
that the app adds rows to and that can also be opened in Excel. Old rows are never edited: a change adds a
new row with the whole contact, and the LAST row for a name is the one that counts. Deleting adds a row
marked Deleted (the old rows stay, so a deleted contact can be added again). Names are matched without
regard to capitals or extra spaces; one phone number belongs to one contact.
Pakistani mobile numbers are kept as 0300-1234567 (+92 300 1234567 and 03001234567 are the same number);
a leading + is kept as 00 so Excel does not read the number as a formula. Export writes a vCard (.vcf)
file that phones and Gmail/Outlook contacts can import; it never overwrites a file.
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


import calendar

from smallapps_win.files import output_file, remove_partial, write_error_message
from smallapps_win.spec import Result

COLUMNS = ["Changed", "Name", "Phone", "Phone 2", "Email", "Address", "City", "Group", "Birthday", "Note", "Status"]
FIELDS = {"phone": "Phone", "phone2": "Phone 2", "email": "Email", "address": "Address", "city": "City",
          "group": "Group", "birthday": "Birthday", "note": "Note"}
FIND, ADD, CHANGE, DELETE, BIRTHDAYS, EXPORT = ("Find contacts", "Add a contact", "Change a contact",
                                                "Delete a contact", "Birthdays coming up", "Export to vCard (.vcf)")
ACTIONS = [FIND, ADD, CHANGE, DELETE, BIRTHDAYS, EXPORT]
DELETED = "Deleted"
CLEAR = "-"   # typed in a field with Change a contact: empty that field
MAX_CONTACTS = 20_000
VCF_TYPES = [("vCard file", "*.vcf"), ("All files", "*.*")]


def phone(value, label: str = "Phone") -> str:
    """'+92 300 1234567', '923001234567', '03001234567' or '0300-1234567' -> '0300-1234567'. Other numbers are
    kept as typed, with a leading + written as 00 ('+44 20 7946 0000' -> '0044 20 7946 0000')."""
    t = clean(value)
    if not t:
        return ""
    digits = re.sub(r"[\s\-().]", "", t)
    if not re.fullmatch(r"\+?\d{7,15}", digits):
        fail(f"{label} \"{t}\" is not a phone number. Write it like 0300-1234567 or +44 20 7946 0000.")
    intl = digits.startswith(("+", "00"))
    core_digits = digits[1:] if digits.startswith("+") else digits[2:] if intl else digits
    if core_digits.startswith("923") and len(core_digits) == 12:
        return f"0{core_digits[2:5]}-{core_digits[5:]}"
    if intl:
        rest = t[1:] if t.startswith("+") else t[2:]
        return "00" + rest.strip()
    if digits.startswith("03") and len(digits) == 11:
        return f"{digits[:4]}-{digits[4:]}"
    if t[0] in "-=@":
        fail(f"{label} \"{t}\" cannot start with {t[0]}.")
    return t


def phone_key(value) -> str:
    """The digits that identify a number: 0300-1234567, +92 300 1234567 and 0092 300 1234567 are one number."""
    d = re.sub(r"\D", "", clean(value))
    if clean(value).startswith("+"):
        d = "00" + d
    if d.startswith("00"):
        d = d[2:]
        return "0" + d[2:] if d.startswith("92") and len(d) == 12 else d
    return "0" + d[2:] if d.startswith("92") and len(d) == 12 else d


def email(value) -> str:
    t = clean(value)
    if t and not re.fullmatch(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[A-Za-z]{2,}", t):
        fail(f"Email \"{t}\" is not an email address. Write it like name@example.com.")
    if len(t) > MAX_TEXT:
        fail(f"Email is too long (at most {MAX_TEXT} characters).")
    return t


def birthday(value, today: date | None = None) -> str:
    """'16-12', '16 Dec', '16-12-1990' or '16-Dec-1990' -> '16-Dec' or '16-Dec-1990'."""
    t = clean(value)
    if not t:
        return ""
    m = re.fullmatch(r"(\d{1,2})[-/. ]+([A-Za-z]{3,9}|\d{1,2})(?:[-/., ]+(\d{4}|\d{2}))?", t)
    mo = None
    if m:
        if m[2].isdigit():
            mo = int(m[2])
        elif m[2][:3].lower() in MONTHS and FULL_MONTHS[MONTHS.index(m[2][:3].lower())].startswith(m[2].lower()):
            mo = MONTHS.index(m[2][:3].lower()) + 1
    year = int(m[3]) if m and m[3] else None
    if year is not None and year < 100:   # Excel saves 16-Dec-1990 back as 16-Dec-90
        year += 2000 if 2000 + year <= (today or date.today()).year else 1900
    try:
        day = date(year or 2000, mo, int(m[1])) if mo else None
    except ValueError:
        day = None
    if day is None:
        fail(f"Birthday \"{t}\" is not a date. Write it day first, e.g. 16-12 or 16-12-1990.")
    if m[3] and not 1900 <= day.year <= (today or date.today()).year:
        fail(f"Birthday {t}: the year should be between 1900 and this year.")
    return f"{day.day:02d}-{MONTHS[day.month - 1].title()}" + (f"-{day.year}" if m[3] else "")


def load(path: Path) -> dict[str, dict]:
    """{name key: contact} from the last row of each name, without deleted contacts. Checks every row."""
    rows = read_book(path, COLUMNS)
    if len(rows) > MAX_CONTACTS * 10:
        fail(f"{path.name} has more rows than this app handles.")
    out: dict[str, dict] = {}
    for n, e in rows:
        name = at_row(n, text, e["Name"], "Name", max_len=80)
        st = key(e["Status"])
        if st not in ("", "deleted"):
            fail(f"Row {n} of the book: Status should be empty or Deleted.")
        if st:
            out.pop(key(name), None)
            continue
        c = {"name": name, "row": n,
             "phone": at_row(n, phone, e["Phone"]), "phone2": at_row(n, phone, e["Phone 2"], "Phone 2"),
             "email": at_row(n, email, e["Email"]),
             "address": at_row(n, text, e["Address"], "Address", required=False, max_len=200),
             "city": at_row(n, text, e["City"], "City", required=False, max_len=40),
             "group": at_row(n, text, e["Group"], "Group", required=False, max_len=40),
             "birthday": at_row(n, birthday, e["Birthday"]), "note": e["Note"]}
        out.pop(key(name), None)  # a changed contact moves to its latest row
        out[key(name)] = c
    owners: dict[str, str] = {}
    for c in out.values():
        for p in {phone_key(c["phone"]), phone_key(c["phone2"])} - {""}:
            if p in owners:
                fail(f"Row {c['row']} of the book: {c['phone'] if phone_key(c['phone']) == p else c['phone2']} is "
                     f"also the number of {owners[p]}. One number can belong to one contact.")
            owners[p] = c["name"]
    return out


def row_of(c: dict, today: date, status: str = "") -> dict:
    return {"Changed": show_date(today), "Name": c["name"], "Phone": c["phone"], "Phone 2": c["phone2"],
            "Email": c["email"], "Address": c["address"], "City": c["city"], "Group": c["group"],
            "Birthday": c["birthday"], "Note": c["note"], "Status": status}


def fields_from(v: dict, today: date, old: dict | None) -> dict:
    """The contact's fields from the form. With an old contact, empty boxes keep the old value and '-' clears."""
    checks = {"phone": phone, "phone2": lambda x: phone(x, "Phone 2"), "email": email,
              "address": lambda x: text(x, "Address", required=False, max_len=200),
              "city": lambda x: text(x, "City", required=False, max_len=40),
              "group": lambda x: text(x, "Group", required=False, max_len=40),
              "birthday": lambda x: birthday(x, today), "note": lambda x: text(x, "Note", required=False, max_len=200)}
    out = {}
    for f, check in checks.items():
        t = clean(v.get(f))
        if old is not None and not t:
            out[f] = old[f]
        elif old is not None and t == CLEAR:
            out[f] = ""
        else:
            out[f] = check(t)
    return out


def matches(c: dict, words: str) -> bool:
    w = key(words)
    if not w:
        return True
    digits = re.sub(r"\D", "", w)
    if len(digits) >= 4 and len(digits) >= len(w.replace(" ", "")) - 3:   # looks like a number
        d = phone_key(w) if len(digits) >= 10 else digits
        return any(d in phone_key(c[f]) for f in ("phone", "phone2") if c[f])
    hay = " ".join(key(c[f]) for f in ("name", "email", "address", "city", "group", "note", "phone", "phone2"))
    return all(part in hay for part in w.split())


def table(contacts: list[dict]) -> tuple[list[str], list[list]]:
    return (["Name", "Phone", "Phone 2", "Email", "City", "Group", "Birthday", "Address", "Note"],
            [[c["name"], c["phone"], c["phone2"], c["email"], c["city"], c["group"], c["birthday"], c["address"],
              c["note"]] for c in contacts])


def sorted_contacts(book: dict[str, dict]) -> list[dict]:
    return sorted(book.values(), key=lambda c: (key(c["name"]), c["name"]))


def find(book: dict[str, dict], words: str, group: str) -> Result:
    found = [c for c in sorted_contacts(book) if matches(c, words) and (not group or key(c["group"]) == key(group))]
    if group and not any(key(c["group"]) == key(group) for c in book.values()):
        find_name(group, {key(c["group"]): c["group"] for c in book.values() if c["group"]}, "group")
    cols, rows = table(found)
    groups: dict[str, int] = {}
    for c in book.values():
        if c["group"]:
            groups[c["group"].title()] = groups.get(c["group"].title(), 0) + 1
    return Result(items=[("Found", f"{len(found)} of {len(book)} contacts"),
                         ("With a phone number", str(sum(bool(c["phone"] or c["phone2"]) for c in found))),
                         ("Groups", ", ".join(f"{g} ({n})" for g, n in sorted(groups.items())) or "none")],
                  columns=cols, rows=rows,
                  note="Search matches any part of the name, number, email, address, city, group or note.")


def next_birthday(bday: str, today: date) -> tuple[date, int | None]:
    parts = bday.split("-")
    d, mo = int(parts[0]), MONTHS.index(parts[1].lower()) + 1
    year = int(parts[2]) if len(parts) == 3 else None

    def on(y):
        if mo == 2 and d == 29 and not calendar.isleap(y):
            return date(y, 2, 28)   # 29 February birthdays are kept on 28 February in other years
        return date(y, mo, d)

    nxt = on(today.year)
    if nxt < today:
        nxt = on(today.year + 1)
    return nxt, (nxt.year - year if year else None)


def birthdays(book: dict[str, dict], today: date, days: int) -> Result:
    up = []
    for c in book.values():
        if c["birthday"]:
            nxt, age = next_birthday(c["birthday"], today)
            gap = (nxt - today).days
            if gap <= days:
                up.append((gap, key(c["name"]), [show_date(nxt), nxt.strftime("%A"),
                                                  "today" if gap == 0 else "tomorrow" if gap == 1 else f"in {gap} days",
                                                  c["name"], age if age is not None else "", c["phone"] or c["phone2"]]))
    up.sort(key=lambda x: (x[0], x[1]))
    with_bday = sum(bool(c["birthday"]) for c in book.values())
    return Result(items=[(f"Birthdays in the next {days} days", str(len(up))),
                         ("Today", ", ".join(r[2][3] for r in up if r[0] == 0) or "none"),
                         ("Contacts with a birthday saved", f"{with_bday} of {len(book)}")],
                  columns=["Date", "Day", "When", "Name", "Turns", "Phone"], rows=[r[2] for r in up],
                  note="Turns is shown when the birth year is saved. 29 February birthdays fall on 28 February in "
                       "other years.")


def vcard_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")


def fold(line: str) -> str:
    """vCard lines longer than 75 bytes are folded (CRLF + space), never inside a UTF-8 letter."""
    out, cur = [], ""
    for ch in line:
        limit = 75 if not out else 74
        if len((cur + ch).encode("utf-8")) > limit:
            out.append(cur)
            cur = ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n ".join(out)


def tel(p: str) -> str:
    return "+" + p[2:].replace(" ", "") if p.startswith("00") else p


def vcard(c: dict) -> str:
    lines = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{vcard_escape(c['name'])}",
             f"N:{vcard_escape(c['name'])};;;;"]
    for p, kind in ((c["phone"], "CELL"), (c["phone2"], "HOME")):
        if p:
            lines.append(f"TEL;TYPE={kind}:{tel(p)}")
    if c["email"]:
        lines.append(f"EMAIL;TYPE=INTERNET:{c['email']}")
    if c["address"] or c["city"]:
        lines.append(f"ADR;TYPE=HOME:;;{vcard_escape(c['address'])};{vcard_escape(c['city'])};;;")
    if c["birthday"]:
        parts = c["birthday"].split("-")
        mo = MONTHS.index(parts[1].lower()) + 1
        lines.append(f"BDAY:{parts[2]}-{mo:02d}-{int(parts[0]):02d}" if len(parts) == 3
                     else f"BDAY:--{mo:02d}{int(parts[0]):02d}")
    if c["group"]:
        lines.append(f"CATEGORIES:{vcard_escape(c['group'])}")
    if c["note"]:
        lines.append(f"NOTE:{vcard_escape(c['note'])}")
    lines.append("END:VCARD")
    return "".join(fold(ln) + "\r\n" for ln in lines)


def export(book: dict[str, dict], path: Path, v: dict) -> Result:
    words, group = clean(v.get("find")), clean(v.get("group"))
    chosen = [c for c in sorted_contacts(book) if matches(c, words) and (not group or key(c["group"]) == key(group))]
    if not chosen:
        fail("No contacts match, so nothing was exported.")
    out = output_file(v.get("vcf"), path.with_name(path.stem + ".vcf"), ".vcf")
    tmp = out.with_name(out.name + ".part")
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write("".join(vcard(c) for c in chosen))
        tmp.replace(out)
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(out, e))
    cols, rows = table(chosen)
    return Result(items=[("Exported", f"{len(chosen)} contact(s)"), ("Saved as", str(out)),
                         ("Left out", f"{len(book) - len(chosen)} (not matching the search or group)")],
                  columns=cols, rows=rows,
                  note="Copy the .vcf file to the phone and open it, or import it in Gmail or Outlook contacts.")


def change(path: Path, book: dict[str, dict], v: dict, action: str, today: date) -> str:
    name = text(v.get("name"), "Name", max_len=80)
    k = key(name)
    if action == ADD:
        if k in book:
            fail(f"{book[k]['name']} is already in the book. Choose {CHANGE} to change their details.")
        c = {"name": name, **fields_from(v, today, None)}
        if not (c["phone"] or c["phone2"] or c["email"] or c["address"]):
            fail("Enter a phone number, an email or an address for the contact.")
        what = f"{name} added"
    else:
        k = find_name(name, {k: c["name"] for k, c in book.items()}, "contact")
        old = book[k]
        if action == DELETE:
            add_checked(path, COLUMNS, row_of(old, today, DELETED), load)
            return f"{old['name']} deleted (the old rows stay in the file; add the contact again to bring it back)."
        new_name = clean(v.get("new_name"))
        c = {"name": text(new_name, "New name", max_len=80) if new_name else old["name"], **fields_from(v, today, old)}
        if key(c["name"]) != k and key(c["name"]) in book:
            fail(f"{book[key(c['name'])]['name']} is already in the book.")
        if not (c["phone"] or c["phone2"] or c["email"] or c["address"]):
            fail("A contact needs a phone number, an email or an address.")
        if all(c[f] == old[f] for f in ("name", *FIELDS)):
            fail(f"Nothing to change: type the new details for {old['name']} (or - to empty a box).")
        what = f"{old['name']} changed" + (f" and renamed to {c['name']}" if c["name"] != old["name"] else "")
    for p in {phone_key(c["phone"]), phone_key(c["phone2"])} - {""}:
        owner = next((o for ok, o in book.items() if ok != k and p in {phone_key(o["phone"]), phone_key(o["phone2"])}),
                     None)
        if owner:
            fail(f"That number is already saved for {owner['name']}.")
    if action == CHANGE and key(c["name"]) != k:
        # renamed: the old name is marked deleted and the new name added, checked together
        n = add_rows(path, [row_of(book[k], today, DELETED), row_of(c, today)])
        return f"Rows {n} and {n + 1}: {what}."
    n = add_checked(path, COLUMNS, row_of(c, today), load)
    return f"Row {n}: {what}."


def add_rows(path: Path, rows: list[dict]) -> int:
    """Append rows, then read the book back; any problem puts the file back exactly as it was."""
    existed = path.exists()
    size = path.stat().st_size if existed else 0
    first = None
    try:
        for r in rows:
            n = append_row(path, COLUMNS, r, refuse_duplicate=False)
            first = first or n
        load(path)
    except InputError as e:
        try:
            if existed:
                with open(path, "r+b") as f:
                    f.truncate(size)
            elif path.exists():
                path.unlink()
        except OSError:
            fail(f"The change could not be saved and the book could not be put back: {e} "
                 f"Delete the rows from row {first} on in Excel.")
        raise
    return first


def run(v: dict, today: date) -> Result:
    action = v.get("action") or FIND
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != ADD)
    book = load(path)
    if action in (ADD, CHANGE, DELETE):
        msg = change(path, book, v, action, today)
        book = load(path)
        shown = clean(v.get("new_name")) or clean(v.get("name"))
        res = find(book, shown if action != DELETE and key(shown) in book else "", "")
        if action != DELETE:
            res.rows = [r for r in res.rows if key(r[0]) == key(shown)]
        res.items.insert(0, ("Done", msg))
        return res
    if not book:
        fail(f"The book {path.name} has no contacts yet. Start with {ADD}.")
    if action == BIRTHDAYS:
        dt = clean(v.get("days"))
        days = int(number(dt, "Days ahead", minimum=0, maximum=366, integer=True)) if dt else 30
        return birthdays(book, today, days)
    if action == EXPORT:
        return export(book, path, v)
    return find(book, clean(v.get("find")), clean(v.get("group")))
