"""Fee Collection Register core: school fee charged each month, receipts for payments, and who still owes.

The register is a CSV file (Date, Student, Class, Entry, Month, Amount, Receipt, Note) that the app adds rows
to and that can also be opened in Excel. Entries:
  Fee charged       the fee for one month (written once per student per month, e.g. Dec-2026)
  Payment received  money received, with its receipt number (numbered 1, 2, 3... unless typed)
  Concession        fee waived (scholarship, sibling discount); it lowers the dues like a payment
  Left school       whole-class charges skip the student from then on (charging them by name still works,
                    for a final month or a student who comes back)
Dues = fees charged - payments - concessions; a negative balance is an advance. Payments clear the oldest
month first, which gives the months still unpaid. Charging a whole class uses each student's own last
monthly fee unless one amount is typed for all. Amounts are kept in whole paisa so totals never drift.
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



_ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
         "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _below_100(n: int) -> str:
    return _ONES[n] if n < 20 else (_TENS[n // 10] + (" " + _ONES[n % 10] if n % 10 else ""))


def _below_1000(n: int) -> str:
    h, r = divmod(n, 100)
    return " ".join(x for x in ((_ONES[h] + " Hundred") if h else "", _below_100(r) if r else "") if x)


def words(paisa: int) -> str:
    """Amount in words the way receipts in Pakistan write it: 125000 rupees -> 'One Lakh Twenty Five Thousand
    Rupees only'. Paisa, if any, are added: 'and 50 Paisa'."""
    rupees, p = divmod(abs(int(paisa)), 100)
    if rupees == 0 and p == 0:
        return "Zero Rupees only"
    parts = []
    crore, rest = divmod(rupees, 10_000_000)
    if crore:
        parts.append((words(crore * 100).replace(" Rupees only", "") if crore >= 100 else _below_100(crore)) + " Crore")
    lakh, rest = divmod(rest, 100_000)
    if lakh:
        parts.append(_below_100(lakh) + " Lakh")
    thousand, rest = divmod(rest, 1000)
    if thousand:
        parts.append(_below_100(thousand) + " Thousand")
    if rest:
        parts.append(_below_1000(rest))
    out = " ".join(parts) + " Rupees" if rupees else ""
    if p:
        out = (out + " and " if out else "") + f"{p} Paisa"
    return out + " only"

from smallapps_win.spec import Result

COLUMNS = ["Date", "Student", "Class", "Entry", "Month", "Amount", "Receipt", "Note"]
FEE, PAID, CONCESSION, LEFT = "Fee charged", "Payment received", "Concession", "Left school"
_WORDS = {FEE: {"fee charged", "fee", "charged", "charge", "monthly fee"},
          PAID: {"payment received", "payment", "paid", "received", "receipt"},
          CONCESSION: {"concession", "discount", "scholarship", "waived", "waiver"},
          LEFT: {"left school", "left", "struck off", "withdrawn"}}
DUES, CHARGE, RECEIVE, CONCEDE, STATEMENT, LEAVE = (
    "Dues list", "Charge a month's fee", "Receive a payment (receipt)", "Give a concession", "Student statement",
    "Mark a student as left")
ACTIONS = [DUES, CHARGE, RECEIVE, CONCEDE, STATEMENT, LEAVE]
MAX_FEE = 10_000_000  # rupees in one entry
MAX_STUDENTS = 3000


def entry_kind(value) -> str:
    k = key(value)
    for kind, ws in _WORDS.items():
        if k in ws:
            return kind
    fail(f"Entry \"{clean(value)}\" should be {FEE}, {PAID}, {CONCESSION} or {LEFT}.")


def parse_month(value, label: str = "Month") -> tuple[int, int]:
    """'Dec-2026', 'December 2026', '12-2026', '12/26' or '2026-12' -> (2026, 12)."""
    t = clean(value)
    if not t:
        fail(f"Enter the {label.lower()}, e.g. Dec-2026.")
    m = re.fullmatch(r"([A-Za-z]{3,9})[-/., ]*(\d{2}|\d{4})", t)
    y = mo = None
    if m and m[1][:3].lower() in MONTHS and FULL_MONTHS[MONTHS.index(m[1][:3].lower())].startswith(m[1].lower()):
        mo, y = MONTHS.index(m[1][:3].lower()) + 1, int(m[2])
    else:
        m = re.fullmatch(r"(\d{1,2})[-/. ](\d{2}|\d{4})", t) or None
        if m:
            mo, y = int(m[1]), int(m[2])
        else:
            m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})", t)
            if m:
                y, mo = int(m[1]), int(m[2])
    if y is not None and y < 100:
        y += 2000
    if mo is None or not 1 <= mo <= 12:
        fail(f"{label} \"{t}\" is not a month. Write it like Dec-2026.")
    if not 1990 <= y <= 2100:
        fail(f"{label} {t} is outside the years 1990 to 2100.")
    return y, mo


def show_month(ym: tuple[int, int]) -> str:
    return f"{MONTHS[ym[1] - 1].title()}-{ym[0]}"


def amount(value, label: str = "Amount", required: bool = True) -> int:
    p = money(value, label, required=required)
    if p > MAX_FEE * 100:
        fail(f"{label} must be at most Rs {MAX_FEE:,}.")
    return p


def receipt_no(value, label: str = "Receipt number") -> str:
    t = clean(value)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9/-]{0,19}", t):
        fail(f"{label} \"{t}\" should be a number like 125 (letters, digits, - and / only).")
    return t


def load(path: Path) -> list[dict]:
    """Every row of the register, checked, in date order (rows of the same day keep their order)."""
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    out = []
    for n, e in rows:
        kind = at_row(n, entry_kind, e["Entry"])
        out.append({"row": n, "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf),
                    "name": at_row(n, text, e["Student"], "Student name"),
                    "cls": at_row(n, text, e["Class"], "Class", required=False, max_len=30), "kind": kind,
                    "month": at_row(n, parse_month, e["Month"]) if kind == FEE else None,
                    "amount": at_row(n, amount, e["Amount"]) if kind != LEFT else 0,
                    "receipt": at_row(n, receipt_no, e["Receipt"]) if kind == PAID and clean(e["Receipt"]) else "",
                    "note": e["Note"]})
    out.sort(key=lambda x: (x["date"], x["row"]))
    check(out)
    return out


def check(entries: list[dict]) -> None:
    """No month charged twice to one student, and no receipt number used twice."""
    months, receipts = {}, {}
    for e in entries:
        if e["kind"] == FEE:
            k = (key(e["name"]), e["month"])
            if k in months:
                fail(f"Row {e['row']} of the register: {e['name']} was already charged for {show_month(e['month'])} "
                     f"in row {months[k]}.")
            months[k] = e["row"]
        if e["receipt"]:
            k = key(e["receipt"])
            if k in receipts:
                fail(f"Row {e['row']} of the register: receipt {e['receipt']} is already used in row {receipts[k]}.")
            receipts[k] = e["row"]


def students(entries: list[dict]) -> dict[str, dict]:
    """{name key: account} with FIFO months unpaid. Fees are cleared oldest month first."""
    out: dict[str, dict] = {}
    for e in entries:
        k = key(e["name"])
        a = out.setdefault(k, {"name": e["name"], "cls": "", "fees": [], "paid": 0, "conc": 0, "left": None,
                               "last_fee": 0, "last_paid": None, "entries": []})
        a["entries"].append(e)
        if e["cls"]:
            a["cls"] = e["cls"]
        if e["kind"] == FEE:
            a["fees"].append((e["month"], e["amount"]))
            a["last_fee"] = e["amount"]
        elif e["kind"] == PAID:
            a["paid"] += e["amount"]
            a["last_paid"] = e["date"]
        elif e["kind"] == CONCESSION:
            a["conc"] += e["amount"]
        else:
            a["left"] = e["date"]
    for a in out.values():
        a["charged"] = sum(x for _, x in a["fees"])
        a["due"] = a["charged"] - a["paid"] - a["conc"]
        a["unpaid"] = unpaid_months(a["fees"], a["paid"] + a["conc"])
    return out


def unpaid_months(fees: list[tuple], cleared: int) -> list[tuple[tuple[int, int], int, int]]:
    """[(month, fee, still owed)] for months not fully paid; money clears the oldest month first."""
    out = []
    for month, fee in sorted(fees, key=lambda f: f[0]):
        use = min(cleared, fee)
        cleared -= use
        if fee - use:
            out.append((month, fee, fee - use))
    return out


def months_text(unpaid) -> str:
    if not unpaid:
        return ""
    parts = [show_month(m) + (" (part)" if owed < fee else "") for m, fee, owed in unpaid]
    return ", ".join(parts) if len(parts) <= 4 else f"{parts[0]} to {parts[-1]} ({len(parts)} months)"


def balance_text(paisa: int) -> str:
    return f"{rs(paisa)} due" if paisa > 0 else f"{rs(-paisa)} advance" if paisa < 0 else "Clear"


def dues_list(entries: list[dict], v: dict) -> Result:
    accts = students(entries)
    cls = clean(v.get("cls"))
    shown = [a for a in accts.values() if not cls or key(a["cls"]) == key(cls)]
    if cls and not shown:
        find_name(cls, {key(a["cls"]): a["cls"] for a in accts.values() if a["cls"]}, "class")
    shown.sort(key=lambda a: (-a["due"], key(a["cls"]), key(a["name"])))
    owing = [a for a in shown if a["due"] > 0]
    rows = [[a["name"], a["cls"], rs(a["charged"]), rs(a["paid"] + a["conc"]), balance_text(a["due"]),
             len(a["unpaid"]) or "", months_text(a["unpaid"]),
             show_date(a["last_paid"]) if a["last_paid"] else "none"] + (["left"] if a["left"] else [""])
            for a in shown]
    collected = sum(e["amount"] for e in entries if e["kind"] == PAID and (not cls or key(accts[key(e["name"])]["cls"]) == key(cls)))
    return Result(items=[("Total dues", rs(sum(a["due"] for a in owing))),
                         ("Students who owe", f"{len(owing)} of {len(shown)}"),
                         ("Collected so far", rs(collected)),
                         ("Advances held", rs(sum(-a["due"] for a in shown if a["due"] < 0)))],
                  columns=["Student", "Class", "Fees charged", "Paid + concession", "Balance", "Months unpaid",
                           "Unpaid months", "Last payment", "Status"],
                  rows=rows, note=("Class " + cls + ". " if cls else "") + "Most owed first. Type a student's name "
                  "and choose Student statement to see every entry.")


def statement(entries: list[dict], who: str) -> Result:
    accts = students(entries)
    k = find_name(who, {k: a["name"] for k, a in accts.items()}, "student")
    a = accts[k]
    bal, rows = 0, []
    for e in a["entries"]:
        if e["kind"] == FEE:
            bal += e["amount"]
        elif e["kind"] in (PAID, CONCESSION):
            bal -= e["amount"]
        rows.append([show_date(e["date"]), e["kind"], show_month(e["month"]) if e["month"] else "", e["receipt"],
                     rs(e["amount"]) if e["kind"] == FEE else "",
                     rs(e["amount"]) if e["kind"] in (PAID, CONCESSION) else "", balance_text(bal), e["note"]])
    return Result(items=[(a["name"], balance_text(a["due"])), ("Class", a["cls"] or "not given"),
                         ("Fees charged", rs(a["charged"])), ("Paid", rs(a["paid"])), ("Concessions", rs(a["conc"])),
                         ("Unpaid months", months_text(a["unpaid"]) or "none")]
                  + ([("Left school", show_date(a["left"]))] if a["left"] else []),
                  columns=["Date", "Entry", "Month", "Receipt", "Charged", "Paid / waived", "Balance", "Note"],
                  rows=rows)


def add_many(path: Path, rows: list[dict]) -> int:
    """Append rows, then read the register back; any problem puts the file back exactly as it was."""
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
            fail(f"The entries could not be added and the register could not be put back: {e} "
                 f"Delete the rows from row {first} on in Excel.")
        raise
    return first


def charge(path: Path, entries: list[dict], v: dict, d: date, today: date) -> Result:
    ym = parse_month(v.get("month"))
    if ym > (today.year + (today.month // 12), today.month % 12 + 1):
        fail(f"{show_month(ym)} is too far ahead. Charge up to next month only.")
    accts = students(entries)
    fixed = amount(v.get("amount"), "Monthly fee (Rs)", required=False)
    who, cls = clean(v.get("student")), clean(v.get("cls"))
    if who:
        k = key(text(who, "Student name"))
        a = accts.get(k)
        if a is None:
            if not fixed:
                fail(f"{who} is a new student: enter the monthly fee (and the class).")
            close = difflib.get_close_matches(k, list(accts), n=1, cutoff=0.85)
            if close and not cls:
                fail(f"{who} is a new student, but {accts[close[0]]['name']} is already in the register. "
                     "Use that name, or enter the class to add someone new.")
            a = {"name": text(who, "Student name"), "cls": "", "last_fee": 0, "left": None}
        targets = [dict(a, cls=text(cls, "Class", required=False, max_len=30) or a["cls"])]
    else:
        targets = [a for a in accts.values() if not a["left"] and (not cls or key(a["cls"]) == key(cls))]
        if cls and not targets:
            if any(key(a["cls"]) == key(cls) for a in accts.values()):
                fail(f"Every student of class {cls} is marked as left school.")
            find_name(cls, {key(a["cls"]): a["cls"] for a in accts.values() if a["cls"] and not a["left"]}, "class")
        if not targets:
            fail("There are no students to charge yet. Type a student's name, class and monthly fee to add the first.")
    done = {key(e["name"]) for e in entries if e["kind"] == FEE and e["month"] == ym}
    new, skipped, missing = [], [], []
    for a in sorted(targets, key=lambda a: (key(a["cls"]), key(a["name"]))):
        if key(a["name"]) in done:
            skipped.append(a["name"])
            continue
        fee = fixed or a["last_fee"]
        if not fee:
            missing.append(a["name"])
            continue
        new.append({"Date": show_date(d), "Student": a["name"], "Class": a["cls"], "Entry": FEE,
                    "Month": show_month(ym), "Amount": plain(fee), "Note": text(v.get("note"), "Note", required=False)})
    if missing:
        fail(f"No monthly fee is known for {', '.join(missing[:5])}{' ...' if len(missing) > 5 else ''}. "
             "Enter the monthly fee, or charge them one by one.")
    if not new:
        fail(f"{show_month(ym)} is already charged to " + (skipped[0] if len(skipped) == 1 else f"all {len(skipped)} students") + ".")
    if len(new) > MAX_STUDENTS:
        fail(f"At most {MAX_STUDENTS:,} students can be charged at once.")
    first = add_many(path, new)
    total = sum(money(r["Amount"], "Amount") for r in new)
    return Result(items=[("Charged", f"{show_month(ym)} fee to {len(new)} student(s)"), ("Total charged", rs(total)),
                         ("Already charged before", str(len(skipped))), ("Register rows", f"{first} to {first + len(new) - 1}")],
                  columns=["Student", "Class", "Fee"], rows=[[r["Student"], r["Class"], rs(money(r["Amount"], "Fee"))] for r in new],
                  note="Students marked as left are not charged." if not who else
                  (f"{targets[0]['name']} is marked as left school; whole-class charges still skip them."
                   if targets[0].get("left") else ""))


def next_receipt(entries: list[dict]) -> str:
    nums = [int(e["receipt"]) for e in entries if e["receipt"].isdigit()]
    return str(max(nums, default=0) + 1)


def receive(path: Path, entries: list[dict], v: dict, d: date, kind: str, school: str) -> Result:
    accts = students(entries)
    if not accts:
        fail("The register has no students yet. Charge a month's fee first.")
    k = find_name(text(v.get("student"), "Student name"), {k: a["name"] for k, a in accts.items()}, "student")
    a = accts[k]
    amt = amount(v.get("amount"))
    rno = ""
    if kind == PAID:
        rno = receipt_no(v.get("receipt")) if clean(v.get("receipt")) else next_receipt(entries)
        if any(key(e["receipt"]) == key(rno) for e in entries):
            fail(f"Receipt {rno} is already used. Leave the receipt number empty to use the next one.")
    elif amt > a["due"]:
        fail(f"A concession of {rs(amt)} is more than {a['name']}'s dues of {rs(max(a['due'], 0))}.")
    row = {"Date": show_date(d), "Student": a["name"], "Class": a["cls"], "Entry": kind, "Amount": plain(amt),
           "Receipt": rno, "Note": text(v.get("note"), "Note", required=False)}
    n = add_checked(path, COLUMNS, row, load)
    after = students(load(path))[k]
    after_owed = {m: owed for m, _, owed in after["unpaid"]}
    for_months = ", ".join(show_month(m) + (" (part)" if after_owed.get(m) else "")
                           for m, _, owed in a["unpaid"] if after_owed.get(m, 0) < owed)
    if kind == PAID and after["due"] < 0:
        for_months = (for_months + ", " if for_months else "") + f"{rs(-after['due'])} in advance"
    done = (f"Row {n}: payment of {rs(amt)} from {a['name']}, receipt {rno}" if kind == PAID else
            f"Row {n}: concession of {rs(amt)} for {a['name']}")
    items = [("Done", done),
             ("Dues before", balance_text(a["due"])), ("Dues now", balance_text(after["due"])),
             ("Months still unpaid", months_text(after["unpaid"]) or "none")]
    txt = None
    if kind == PAID:
        lines = ([school.upper()] if school else []) + [
            f"FEE RECEIPT No. {rno}", f"Date: {show_date(d)}",
            f"Received from: {a['name']}" + (f" (Class {a['cls']})" if a["cls"] else ""),
            f"Amount: {rs(amt)}", f"In words: {words(amt)}"] + ([f"For: {for_months}"] if for_months else []) + [
            f"Dues before: {balance_text(a['due'])}", f"Balance now: {balance_text(after['due'])}", "",
            "Received by: ____________________"]
        txt = "\n".join(lines)
    return Result(items=items, text=txt, note="Copy the receipt to print it, or paste it into a message to the parent."
                  if txt else "")


def leave(path: Path, entries: list[dict], v: dict, d: date) -> Result:
    accts = students(entries)
    k = find_name(text(v.get("student"), "Student name"), {k: a["name"] for k, a in accts.items()}, "student")
    a = accts[k]
    if a["left"]:
        fail(f"{a['name']} is already marked as left on {show_date(a['left'])}.")
    row = {"Date": show_date(d), "Student": a["name"], "Class": a["cls"], "Entry": LEFT,
           "Note": text(v.get("note"), "Note", required=False)}
    n = add_checked(path, COLUMNS, row, load)
    return Result(items=[("Done", f"Row {n}: {a['name']} marked as left school on {show_date(d)}"),
                         ("Dues still owed", balance_text(a["due"])), ("Unpaid months", months_text(a["unpaid"]) or "none")],
                  note="No more monthly fees will be charged to this student. Dues already owed stay in the list.")


def run(v: dict, today: date) -> Result:
    action = v.get("action") or DUES
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != CHARGE)
    entries = load(path)
    if action != CHARGE and not entries:
        fail(f"The register {path.name} has no entries yet. Start by charging a month's fee.")
    if action == DUES:
        return dues_list(entries, v)
    if action == STATEMENT:
        who = clean(v.get("student"))
        if not who:
            fail("Type the student's name to see their statement.")
        return statement(entries, who)
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    if action == CHARGE:
        return charge(path, entries, v, d, today)
    if action == LEAVE:
        return leave(path, entries, v, d)
    school = text(v.get("school"), "School name", required=False, max_len=80)
    return receive(path, entries, v, d, PAID if action == RECEIVE else CONCESSION, school)
