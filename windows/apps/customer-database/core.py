"""Customer Database core: the business's customer list kept in a CSV file, with search and export.

The file has one row per change (Changed, Code, Name, Phone, Email, City, Address, Type, NTN / CNIC, Credit
limit, Note, Status) and can also be opened in Excel. Old rows are never edited: a change adds a new row
with the whole customer, and the LAST row of a code is the one that counts; marking a customer inactive
adds a row with Status Inactive (the history stays). Every customer gets a code (C-0001, C-0002, ...) so two
customers with the same name stay apart. A phone number belongs to one active customer, which stops the
same customer being added twice. Pakistani mobiles are kept as 0300-1234567; a CNIC as 12345-1234567-1 and
an NTN as 1234567-8. Search matches every word typed against all the fields; export writes the customers
found to a new CSV (for Excel, billing or SMS software) or a vCard file (for phones), never over a file.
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

from smallapps_win.files import output_file, remove_partial, write_error_message
from smallapps_win.spec import Result

COLUMNS = ["Changed", "Code", "Name", "Phone", "Email", "City", "Address", "Type", "NTN / CNIC", "Credit limit",
           "Note", "Status"]
FIELDS = {"phone": "Phone", "email": "Email", "city": "City", "address": "Address", "type": "Type",
          "tax_id": "NTN / CNIC", "limit": "Credit limit", "note": "Note"}
SEARCH, ADD, CHANGE, INACTIVE, EXPORT = ("Search customers", "Add a customer", "Change a customer",
                                         "Mark a customer inactive", "Export the customers found")
ACTIONS = [SEARCH, ADD, CHANGE, INACTIVE, EXPORT]
TYPES = ["Retail", "Wholesale", "Corporate", "Other"]
ANY = "Any type"
CLEAR = "-"
MAX_CUSTOMERS = 50_000
EXPORT_TYPES = [("CSV file", "*.csv"), ("vCard file", "*.vcf"), ("All files", "*.*")]


def phone(value, label: str = "Phone") -> str:
    """'+92 300 1234567', '923001234567', '03001234567' or '0300-1234567' -> '0300-1234567'. Landlines and
    foreign numbers are kept as typed, with a leading + written as 00 so Excel does not see a formula."""
    t = clean(value)
    if not t:
        return ""
    digits = re.sub(r"[\s\-().]", "", t)
    if not re.fullmatch(r"\+?\d{7,15}", digits):
        fail(f"{label} \"{t}\" is not a phone number. Write it like 0300-1234567 or 042-35761234.")
    intl = digits.startswith(("+", "00"))
    core_digits = digits[1:] if digits.startswith("+") else digits[2:] if intl else digits
    if core_digits.startswith("923") and len(core_digits) == 12:
        return f"0{core_digits[2:5]}-{core_digits[5:]}"
    if intl:
        return "00" + (t[1:] if t.startswith("+") else t[2:]).strip()
    if digits.startswith("03") and len(digits) == 11:
        return f"{digits[:4]}-{digits[4:]}"
    return t


def phone_key(value) -> str:
    """The digits that identify a number: 0300-1234567 and +92 300 1234567 are one number."""
    d = re.sub(r"\D", "", clean(value))
    if d.startswith("00"):
        d = d[2:]
    return "0" + d[2:] if d.startswith("92") and len(d) == 12 else d


def email(value) -> str:
    t = clean(value)
    if t and not re.fullmatch(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[A-Za-z]{2,}", t):
        fail(f"Email \"{t}\" is not an email address. Write it like name@example.com.")
    if len(t) > MAX_TEXT:
        fail(f"Email is too long (at most {MAX_TEXT} characters).")
    return t


def tax_id(value) -> str:
    """A CNIC (13 digits) as 12345-1234567-1, an NTN (8 digits) as 1234567-8; empty is allowed."""
    t = clean(value)
    if not t:
        return ""
    d = re.sub(r"[\s\-]", "", t)
    if re.fullmatch(r"\d{13}", d):
        return f"{d[:5]}-{d[5:12]}-{d[12]}"
    if re.fullmatch(r"\d{8}", d):
        return f"{d[:7]}-{d[7]}"
    if re.fullmatch(r"\d{7}", d):
        return d
    fail(f"NTN / CNIC \"{t}\" should be a CNIC (13 digits, 12345-1234567-1) or an NTN (1234567-8).")


def ctype(value) -> str:
    t = clean(value)
    if not t:
        return ""
    for x in TYPES:
        if key(x) == key(t):
            return x
    fail(f"Type \"{t}\" should be one of {', '.join(TYPES)}.")


def limit(value) -> str:
    t = clean(value)
    return plain(money(t, "Credit limit", allow_zero=True)) if t else ""


def code_of(value) -> str:
    """'c-7', 'C7' and 'C-0007' are the same code: C-0007."""
    t = clean(value).upper()
    m = re.fullmatch(r"([A-Z]{0,4})-?(\d{1,7})", t)
    if not m:
        fail(f"Customer code \"{clean(value)}\" should be like C-0001.")
    return f"{m[1] or 'C'}-{int(m[2]):04d}"


def load(path: Path) -> dict[str, dict]:
    """{code: customer} from the last row of each code, inactive ones included. Checks every row."""
    rows = read_book(path, COLUMNS)
    if len(rows) > MAX_CUSTOMERS * 10:
        fail(f"{path.name} has more rows than this app handles.")
    out: dict[str, dict] = {}
    for n, e in rows:
        code = at_row(n, code_of, e["Code"])
        st = key(e["Status"])
        if st not in ("", "active", "inactive"):
            fail(f"Row {n} of the book: Status should be empty, Active or Inactive.")
        changed = at_row(n, parse_date, e["Changed"], "Changed")
        c = {"code": code, "row": n, "active": st != "inactive",
             "name": at_row(n, text, e["Name"], "Name", max_len=80),
             "phone": at_row(n, phone, e["Phone"]), "email": at_row(n, email, e["Email"]),
             "city": at_row(n, text, e["City"], "City", required=False, max_len=40),
             "address": at_row(n, text, e["Address"], "Address", required=False, max_len=200),
             "type": at_row(n, ctype, e["Type"]), "tax_id": at_row(n, tax_id, e["NTN / CNIC"]),
             "limit": at_row(n, limit, e["Credit limit"]),
             "note": at_row(n, text, e["Note"], "Note", required=False, max_len=200),
             "since": out[code]["since"] if code in out else changed, "changed": changed}
        out[code] = c
    owners: dict[str, dict] = {}
    for c in out.values():
        p = phone_key(c["phone"])
        if p and c["active"]:
            if p in owners:
                fail(f"Row {c['row']} of the book: {c['phone']} is also the number of {owners[p]['name']} "
                     f"({owners[p]['code']}). One number can belong to one active customer.")
            owners[p] = c
    return out


def next_code(book: dict[str, dict]) -> str:
    best = 0
    for code in book:
        m = re.search(r"(\d+)$", code)
        best = max(best, int(m[1])) if m else best
    return f"C-{best + 1:04d}"


def row_of(c: dict, today: date) -> dict:
    return {"Changed": show_date(today), "Code": c["code"], "Name": c["name"], "Phone": c["phone"],
            "Email": c["email"], "City": c["city"], "Address": c["address"], "Type": c["type"],
            "NTN / CNIC": c["tax_id"], "Credit limit": c["limit"], "Note": c["note"],
            "Status": "" if c["active"] else "Inactive"}


def fields_from(v: dict, old: dict | None) -> dict:
    """The fields typed in the form; with an old customer an empty box keeps the old value and - empties it."""
    checks = {"phone": phone, "email": email, "city": lambda x: text(x, "City", required=False, max_len=40),
              "address": lambda x: text(x, "Address", required=False, max_len=200), "type": ctype,
              "tax_id": tax_id, "limit": limit, "note": lambda x: text(x, "Note", required=False, max_len=200)}
    out = {}
    for f, check in checks.items():
        raw = clean(v.get(f))
        if key(raw) == key(ANY):
            raw = ""
        if old is not None and raw == CLEAR:
            out[f] = ""
        elif old is not None and not raw:
            out[f] = old[f]
        else:
            out[f] = check(raw)
    return out


def matches(c: dict, words: str) -> bool:
    """Every word must be found in some field; a word of 4 or more digits is also looked for in the phone
    number written any way (03001234567, +92 300 1234567)."""
    hay = key(" ".join(str(c[f]) for f in ("code", "name", "phone", "email", "city", "address", "type", "tax_id",
                                            "note")))
    pd = phone_key(c["phone"])
    for w in key(words).split():
        if w in hay:
            continue
        wd = re.sub(r"\D", "", w)
        if pd and len(wd) >= 4 and re.fullmatch(r"[\d+\-()]+", w) and (wd in pd or phone_key(wd) in pd):
            continue
        return False
    return True


def chosen(book: dict[str, dict], v: dict) -> list[dict]:
    words = clean(v.get("find"))
    city = key(v.get("city"))
    t = clean(v.get("type"))
    t = "" if key(t) == key(ANY) else ctype(t)
    inactive = bool(v.get("inactive"))
    out = [c for c in book.values() if (c["active"] or inactive) and matches(c, words)
           and (not city or key(c["city"]) == city) and (not t or c["type"] == t)]
    return sorted(out, key=lambda c: (key(c["name"]), c["code"]))


def table(cs: list[dict]) -> tuple[list[str], list[list]]:
    return (["Code", "Name", "Phone", "City", "Type", "NTN / CNIC", "Credit limit", "Customer since", "Note", "Status"],
            [[c["code"], c["name"], c["phone"], c["city"], c["type"], c["tax_id"],
              rs(money(c["limit"], "Credit limit", allow_zero=True)) if c["limit"] else "", show_date(c["since"]),
              c["note"], "Active" if c["active"] else "Inactive"] for c in cs])


def vcard_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")


def fold(line: str) -> str:
    """vCard lines longer than 75 bytes are folded (CRLF + space), never inside a UTF-8 letter."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode("utf-8")) > (75 if not out else 74):
            out.append(cur)
            cur = ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n ".join(out)


def vcard(c: dict) -> str:
    lines = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{vcard_escape(c['name'])}", f"N:{vcard_escape(c['name'])};;;;",
             f"ORG:{vcard_escape(c['name'])}"]
    if c["phone"]:
        tel = "+" + c["phone"][2:].replace(" ", "") if c["phone"].startswith("00") else c["phone"]
        lines.append(f"TEL;TYPE=CELL:{tel}")
    if c["email"]:
        lines.append(f"EMAIL;TYPE=INTERNET:{c['email']}")
    if c["address"] or c["city"]:
        lines.append(f"ADR;TYPE=WORK:;;{vcard_escape(c['address'])};{vcard_escape(c['city'])};;;")
    lines.append(f"NOTE:{vcard_escape(' '.join(x for x in (c['code'], c['type'], c['note']) if x))}")
    lines.append("END:VCARD")
    return "".join(fold(ln) + "\r\n" for ln in lines)


def export(book: dict[str, dict], path: Path, v: dict) -> Result:
    cs = chosen(book, v)
    if not cs:
        fail("No customers match, so nothing was exported.")
    want = clean(v.get("out")).strip('"')
    is_vcf = want.lower().endswith(".vcf")
    out = output_file(want, path.with_name(path.stem + " export.csv"), ".vcf" if is_vcf else ".csv")
    cols, rows = table(cs)
    tmp = out.with_name(out.name + ".part")
    try:
        if is_vcf:
            with open(tmp, "w", encoding="utf-8", newline="") as f:
                f.write("".join(vcard(c) for c in cs))
        else:
            with open(tmp, "w", encoding="utf-8-sig", newline="") as f:   # BOM: Excel shows Urdu names
                w = csv.writer(f, lineterminator="\r\n")
                w.writerow(cols[:-1] + ["Email", "Address"])
                for c, r in zip(cs, rows):
                    w.writerow([cell_out(x) for x in r[:-1] + [c["email"], c["address"]]])
        tmp.replace(out)
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(out, e))
    return Result(items=[("Exported", f"{len(cs)} customer{'s' if len(cs) != 1 else ''}"), ("Saved as", str(out)),
                         ("Left out", f"{len(book) - len(cs)} (not matching, or inactive)")],
                  columns=cols, rows=rows,
                  note="A .vcf file opens on phones and in Gmail or Outlook contacts; a .csv opens in Excel.")


def change(path: Path, book: dict[str, dict], v: dict, action: str, today: date) -> tuple[str, str]:
    if action == ADD:
        name = text(v.get("name"), "Name", max_len=80)
        c = {"code": next_code(book), "name": name, "active": True, **fields_from(v, None)}
        if not (c["phone"] or c["email"] or c["address"]):
            fail("Enter a phone number, an email or an address for the customer.")
        same = [o for o in book.values() if o["active"] and key(o["name"]) == key(name)
                and key(o["city"]) == key(c["city"])]
        if same and not v.get("allow_same_name"):
            fail(f"{same[0]['name']} in {same[0]['city'] or 'no city'} is already customer {same[0]['code']}. "
                 "Change that customer, or tick Same name is a different customer.")
        what = f"{name} added as {c['code']}"
    else:
        wanted = clean(v.get("code"))
        if not wanted:
            fail("Enter the customer code (search first to see it), e.g. C-0007.")
        code = code_of(wanted)
        if code not in book:
            fail(f"There is no customer {code} in this file.")
        old = book[code]
        if action == INACTIVE:
            if not old["active"]:
                fail(f"{old['name']} ({code}) is already inactive.")
            c = {**old, "active": False}
            n = add_checked(path, COLUMNS, row_of(c, today), load, refuse_duplicate=False)
            return f"Row {n}: {old['name']} ({code}) marked inactive. Change it to make it active again.", code
        new_name = clean(v.get("name"))
        c = {"code": code, "name": text(new_name, "Name", max_len=80) if new_name else old["name"], "active": True,
             **fields_from(v, old)}
        if not (c["phone"] or c["email"] or c["address"]):
            fail("A customer needs a phone number, an email or an address.")
        if all(c[f] == old[f] for f in ("name", "active", *FIELDS)):
            fail(f"Nothing to change: type the new details for {old['name']} (or - to empty a box).")
        what = f"{old['name']} ({code}) changed" + ("" if old["active"] else " and made active again")
    p = phone_key(c["phone"])
    owner = next((o for o in book.values() if o["code"] != c["code"] and o["active"] and p and phone_key(o["phone"]) == p),
                 None)
    if owner:
        fail(f"{c['phone']} is already the number of {owner['name']} ({owner['code']}).")
    n = add_checked(path, COLUMNS, row_of(c, today), load, refuse_duplicate=False)
    return f"Row {n}: {what}.", c["code"]


def run(v: dict, today: date) -> Result:
    action = clean(v.get("action")) or SEARCH
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != ADD)
    book = load(path) if path.is_file() else {}
    if action == EXPORT:
        return export(book, path, v)
    done = ""
    if action in (ADD, CHANGE, INACTIVE):
        done, code = change(path, book, v, action, today)
        book = load(path)
        cs = [book[code]]
    else:
        cs = chosen(book, v)
    active = [c for c in book.values() if c["active"]]
    by_type = {t: sum(c["type"] == t for c in active) for t in TYPES}
    cols, rows = table(cs)
    items = [("Found" if not done else "Done", done or f"{len(cs)} customer{'s' if len(cs) != 1 else ''}"),
             ("Active customers", str(len(active))),
             ("By type", ", ".join(f"{t} {n}" for t, n in by_type.items() if n) or "no types given"),
             ("Cities", str(len({key(c['city']) for c in active if c['city']}))),
             ("Inactive", str(len(book) - len(active)))]
    return Result(items=items, columns=cols, rows=rows,
                  note=f"The customer file is {path}; it can also be opened in Excel. "
                       "Search by any word or part of a number; empty = everyone.")
