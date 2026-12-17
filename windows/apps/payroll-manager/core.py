"""Payroll Manager core: a month's salaries for every staff member, with salary slips as a PDF.

The staff list is a table (pasted from Excel, typed with | between columns, or a CSV file) whose first row
names the columns. Name and Basic are needed; any number of allowance columns (House rent, Conveyance,
Medical, ... or just Allowances) are earnings; Advance, Loan, Income tax, Fine and other deduction columns
are taken off; Absent days (unpaid leave) and Overtime hours are worked out:
  monthly pay      = basic + allowances
  day rate         = monthly pay / days (the days in that month, 30, or 26 working days: an input)
  absent deduction = day rate x absent days
  overtime pay     = day rate / hours a day x overtime hours x overtime multiple (2 = double, as the
                     Factories Act 1934 sets for factory workers; an input)
  net pay          = monthly pay - absent deduction + overtime - deductions - EOBI share (an input)
Worked-out amounts are rounded half up to whole rupees, as salary slips show them; typed amounts are kept
exactly. Income tax is typed per person because slabs change every budget. Totals are added from the
rounded lines, so the slips and the totals always agree.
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

# ---------- a small PDF writer (built-in Helvetica, A4, several pages) ----------
from smallapps_win.files import output_file, remove_partial, write_error_message
from smallapps_win.pdf import text_width

PDF_TYPES = [("PDF", "*.pdf"), ("All files", "*.*")]
PAGE_W, PAGE_H, MARGIN = 595.28, 841.89, 42   # A4 in points


def pdf_text(value, label: str, *, required: bool = False, max_len: int = MAX_TEXT, multiline: bool = False) -> str:
    """Text for the PDF: tidied, and only letters the built-in PDF font has."""
    if multiline:
        lines = [clean(x) for x in str(value or "").splitlines() if clean(x)]
        if len(lines) > 8:
            fail(f"{label} can have at most 8 lines.")
        out = "\n".join(lines)
        for ln in lines:
            if len(ln) > max_len:
                fail(f"A line of {label} is too long (at most {max_len} characters).")
    else:
        out = clean(value)
        if len(out) > max_len:
            fail(f"{label} is too long (at most {max_len} characters).")
    if required and not out:
        fail(f"Enter the {label.lower()}.")
    try:
        out.encode("cp1252")
    except UnicodeEncodeError:
        fail(f"{label} can use English letters, digits and common symbols only (the PDF's built-in font has no "
             "other scripts, such as Urdu).")
    return out


def _esc(s: str) -> bytes:
    return s.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


class Page:
    def __init__(self):
        self.ops: list[bytes] = []

    def text(self, x: float, y: float, s: str, size: float = 10, bold: bool = False, align: str = "left",
             gray: float = 0.0) -> None:
        if not s:
            return
        w = text_width(s, size) * (1.04 if bold else 1)
        x = x - w if align == "right" else x - w / 2 if align == "center" else x
        self.ops.append(f"{gray:.2f} g BT /{'F2' if bold else 'F1'} {size:.1f} Tf {x:.2f} {y:.2f} Td (".encode()
                        + _esc(s) + b") Tj ET")

    def line(self, x1, y1, x2, y2, width: float = 0.6, gray: float = 0.6) -> None:
        self.ops.append(f"{gray:.2f} G {width:.2f} w {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S".encode())

    def box(self, x, y, w, h, gray: float = 0.93) -> None:
        self.ops.append(f"{gray:.2f} g {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f".encode())


def wrap(s: str, width: float, size: float) -> list[str]:
    out, cur = [], ""
    for word in s.split(" "):
        while text_width(word, size) > width:   # a very long word is cut
            cut = len(word)
            while cut > 1 and text_width(word[:cut], size) > width:
                cut -= 1
            if cur:
                out.append(cur)
                cur = ""
            out.append(word[:cut])
            word = word[cut:]
        trial = f"{cur} {word}".strip()
        if text_width(trial, size) <= width:
            cur = trial
        else:
            out.append(cur)
            cur = word
    if cur:
        out.append(cur)
    return out or [""]


def write_pdf(pages: list[Page], out: Path, title: str) -> None:
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
            b"<< /Title (" + _esc(title) + b") /Producer (smallApps) >>"]
    kids = []
    for p in pages:
        stream = b"\n".join(p.ops)
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
        objs.append((f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] /Resources << /Font << "
                     f"/F1 3 0 R /F2 4 0 R >> >> /Contents {len(objs)} 0 R >>").encode())
        kids.append(len(objs))
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
    data = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(data))
        data += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(data)
    data += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    data += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    data += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R /Info 5 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    tmp = out.with_name(out.name + ".part")
    try:
        with open(tmp, "xb") as f:
            f.write(bytes(data))
        tmp.replace(out)
    except FileExistsError:
        fail(f"{tmp.name} is in the way (left from an earlier try). Delete it or choose another name.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(out, e))

import calendar
from fractions import Fraction

from smallapps_win.spec import Result

BASES = ["Days in the month", "30 days", "26 working days"]
MAX_STAFF = 2000
MAX_PAY = 10 ** 8              # rupees a month for one person
SKIP_WORDS = {"designation", "post", "job", "title", "department", "dept", "cnic", "id", "employee id",
              "emp id", "code", "bank account", "account", "account no", "phone", "mobile", "note", "notes",
              "remarks"}
NAME_WORDS = {"name", "employee", "employee name", "staff", "staff name"}
DESIG_WORDS = {"designation", "post", "job", "title"}
BASIC_WORDS = {"basic", "basic pay", "basic salary", "salary", "pay"}
ABSENT_WORDS = {"absent", "absent days", "absents", "leave without pay", "unpaid leave", "unpaid days", "lwp"}
OT_WORDS = {"overtime", "overtime hours", "ot", "ot hours", "overtime (hours)"}
EARN_HINTS = ("allowance", "house rent", "conveyance", "medical", "utilit", "bonus", "incentive", "commission",
              "arrears", "fuel", "mobile allowance", "special pay")
DEDUCT_HINTS = ("advance", "loan", "tax", "fine", "deduction", "provident", "pf", "security", "penalty",
                "mess", "eobi", "recovery")
SLIP_TYPES = PDF_TYPES


def month(value, today: date) -> tuple[int, int]:
    """'12-2026', '12/2026', '2026-12', 'Dec 2026' or 'December-26' -> (2026, 12). Empty = this month."""
    t = clean(value)
    if not t:
        return today.year, today.month
    m = re.fullmatch(r"(\d{1,2})[-/. ](\d{4}|\d{2})", t) or None
    if m:
        mo, y = int(m[1]), int(m[2])
    elif re.fullmatch(r"(\d{4})[-/.](\d{1,2})", t):
        y, mo = (int(x) for x in re.split(r"[-/.]", t))
    else:
        m = re.fullmatch(r"([A-Za-z]{3,9})[-/., ]+(\d{4}|\d{2})", t)
        if not m or m[1][:3].lower() not in MONTHS or not FULL_MONTHS[MONTHS.index(m[1][:3].lower())].startswith(m[1].lower()):
            fail(f"Month \"{t}\" is not a month. Write it like 12-2026 or Dec 2026.")
        mo, y = MONTHS.index(m[1][:3].lower()) + 1, int(m[2])
    y = 2000 + y if y < 100 else y
    if not 1 <= mo <= 12:
        fail(f"Month \"{t}\" is not a month. Write it like 12-2026 or Dec 2026.")
    if not 2000 <= y <= 2100:
        fail(f"Month {t} is outside the years 2000 to 2100.")
    return y, mo


def month_name(ym: tuple[int, int]) -> str:
    return f"{FULL_MONTHS[ym[1] - 1].title()} {ym[0]}"


def split_line(ln: str) -> list[str]:
    if "\t" in ln:
        return [c.strip() for c in ln.split("\t")]
    if "|" in ln:
        return [c.strip() for c in ln.split("|")]
    return [ln.strip()]


def staff_table(text_value, file_value) -> tuple[list[str], list[tuple[int, list[str]]], str]:
    """(header, [(line number, cells)], where) from the CSV file if one is chosen, else from the box."""
    f = clean(file_value).strip('"')
    if f:
        p = Path(f)
        if p.suffix.lower() in (".xlsx", ".xls", ".xlsm", ".ods"):
            fail(f"{p.name} is an Excel file. In Excel use Save As, CSV, or copy the rows into the box.")
        if not p.is_file():
            fail(f"File not found: {p}")
        _, body, _ = _read_text(p)
        lines = body.splitlines()
        first = next((ln for ln in lines if ln.strip()), "")
        rows = list(csv.reader(io.StringIO(body), delimiter=_delimiter(first)))
        where = f"row {{}} of {p.name}"
    else:
        rows = [split_line(ln) for ln in str(text_value or "").splitlines()]
        where = "line {} of the staff list"
    numbered = [(i, r) for i, r in enumerate(rows, 1) if any(c.strip() for c in r)]
    if len(numbered) < 2:
        fail("Give the staff list: a first row naming the columns (Name | Basic | ...), then one row per person.")
    if len(numbered) > MAX_STAFF + 1:
        fail(f"The staff list can have at most {MAX_STAFF} people.")
    return [clean(c) for c in numbered[0][1]], numbered[1:], where


def classify(header: list[str], originals: list[str]) -> dict:
    """Which column is which. Unknown columns are refused so a typo never drops a deduction silently."""
    roles: dict = {"earn": [], "deduct": [], "skip": []}
    for j, h in enumerate(header):
        if not h:
            continue
        if h in NAME_WORDS and "name" not in roles:
            roles["name"] = j
        elif h in DESIG_WORDS and "desig" not in roles:
            roles["desig"] = j
        elif h in BASIC_WORDS and "basic" not in roles:
            roles["basic"] = j
        elif h in ABSENT_WORDS:
            roles["absent"] = j
        elif h in OT_WORDS:
            roles["ot"] = j
        elif any(w in h for w in EARN_HINTS):
            roles["earn"].append(j)
        elif any(w in h for w in DEDUCT_HINTS):
            roles["deduct"].append(j)
        elif h in SKIP_WORDS:
            roles["skip"].append(j)
        else:
            fail(f"The staff list has a column \"{originals[j]}\" this app does not know. Use names like Basic, "
                 "House rent allowance, Absent days, Overtime hours, Advance, Income tax (or remove the column).")
    for need, label in (("name", "Name"), ("basic", "Basic")):
        if need not in roles:
            fail(f"The staff list has no \"{label}\" column. The first row should name the columns, "
                 "e.g. Name | Basic | Allowances | Absent days | Overtime hours | Advance | Income tax.")
    return roles


def rupees_amount(cell, label: str) -> int:
    """Paisa from a typed amount; empty = 0."""
    return money(cell, label, allow_zero=True, required=False)


def round_rupee(x: Fraction) -> int:
    """Paisa rounded half up to whole rupees."""
    r = Fraction(x) / 100
    return int(r + Fraction(1, 2)) * 100 if r >= 0 else -int(-r + Fraction(1, 2)) * 100


def payroll(v: dict, today: date) -> dict:
    ym = month(v.get("month"), today)
    dim = calendar.monthrange(*ym)[1]
    basis = clean(v.get("basis")) or BASES[0]
    if basis not in BASES:
        fail("Choose how the day rate is worked out.")
    days = {BASES[0]: dim, BASES[1]: 30, BASES[2]: 26}[basis]
    hours = Fraction(str(number(clean(v.get("hours")) or "8", "Hours in a working day", minimum=1, maximum=16)))
    ot_x = Fraction(str(number(clean(v.get("ot_rate")) or "2", "Overtime multiple", minimum=1, maximum=5)))
    eobi = money(v.get("eobi"), "EOBI share", allow_zero=True, required=False)
    if eobi > 100_000 * 100:
        fail("EOBI share must be at most Rs 100,000 a month.")
    header, rows, where = staff_table(v.get("staff"), v.get("staff_file"))
    roles = classify([key(h) for h in header], header)
    staff, seen = [], {}
    for n, cells in rows:
        at = where.format(n)
        cells = cells + [""] * (len(header) - len(cells))

        def cell(j):
            return cells[j] if j is not None and j < len(cells) else ""
        try:
            name = text(cell(roles["name"]), "Name", max_len=60)
            if key(name) in seen:
                fail(f"{name} is listed twice (also on {seen[key(name)]}).")
            seen[key(name)] = at
            basic = money(cell(roles["basic"]), f"Basic of {name}")
            earn = [(header_label(header, j), rupees_amount(cell(j), f"{header_label(header, j)} of {name}"))
                    for j in roles["earn"]]
            ded = [(header_label(header, j), rupees_amount(cell(j), f"{header_label(header, j)} of {name}"))
                   for j in roles["deduct"]]
            absent = Fraction(str(number(cell(roles.get("absent")) or "0", f"Absent days of {name}", minimum=0,
                                         maximum=days)))
            if absent * 2 != int(absent * 2):
                fail(f"Absent days of {name} should be whole or half days.")
            ot = Fraction(str(number(cell(roles.get("ot")) or "0", f"Overtime hours of {name}", minimum=0,
                                     maximum=400)))
        except InputError as e:
            fail(f"On {at}: {e}")
        monthly = basic + sum(a for _, a in earn)
        if monthly > MAX_PAY * 100:
            fail(f"On {at}: the pay of {name} is more than Rs {MAX_PAY:,} a month. Check the amounts.")
        day_rate = Fraction(monthly, days)
        absent_amt = round_rupee(day_rate * absent)
        ot_amt = round_rupee(day_rate / hours * ot_x * ot)
        gross = monthly - absent_amt + ot_amt
        deductions = [(lbl, a) for lbl, a in ded if a]
        if eobi:
            deductions.append(("EOBI (employee share)", eobi))
        total_ded = sum(a for _, a in deductions)
        net = gross - total_ded
        if net < 0:
            fail(f"On {at}: the deductions of {name} ({rs(total_ded)}) are more than the pay earned "
                 f"({rs(gross)}). Carry the rest of the advance to next month.")
        staff.append({"name": name, "desig": clean(cell(roles.get("desig"))) if roles.get("desig") is not None else "",
                      "basic": basic, "earn": [(lbl, a) for lbl, a in earn if a], "monthly": monthly,
                      "absent": absent, "absent_amt": absent_amt, "ot": ot, "ot_amt": ot_amt, "gross": gross,
                      "deductions": deductions, "total_ded": total_ded, "net": net, "day_rate": day_rate})
    return {"month": ym, "days_in_month": dim, "basis": basis, "days": days, "hours": hours, "ot_x": ot_x,
            "staff": staff}


def header_label(header: list[str], j: int) -> str:
    return header[j]


def show_num(f: Fraction) -> str:
    return f"{float(f):g}"


# ---------- salary slips, two to an A4 page ----------

def draw_slip(page: Page, top: float, p: dict, pr: dict, business: str) -> None:
    L, R = MARGIN, PAGE_W - MARGIN
    mid = (L + R) / 2 + 10
    y = top
    page.text(L, y, business or "Salary slip", 14, bold=True)
    page.text(R, y, f"Salary slip - {month_name(pr['month'])}", 11, bold=True, align="right", gray=0.25)
    y -= 20
    page.text(L, y, f"Name: {p['name']}", 10, bold=True)
    if p["desig"]:
        page.text(mid, y, f"Designation: {p['desig']}", 10)
    y -= 14
    paid_days = Fraction(pr["days"]) - p["absent"]
    page.text(L, y, f"Days: {pr['days']} ({pr['basis'].lower()}), absent {show_num(p['absent'])}, "
                    f"paid {show_num(paid_days)}", 9, gray=0.25)
    if p["ot"]:
        page.text(mid, y, f"Overtime: {show_num(p['ot'])} hours at {show_num(pr['ot_x'])}x", 9, gray=0.25)
    y -= 10
    page.box(L, y - 14, R - L, 18)
    page.text(L + 4, y - 9, "Earnings", 9, bold=True)
    page.text(mid - 14, y - 9, "Rs", 9, bold=True, align="right")
    page.text(mid + 4, y - 9, "Deductions", 9, bold=True)
    page.text(R - 4, y - 9, "Rs", 9, bold=True, align="right")
    y -= 30
    earn = [("Basic", p["basic"])] + p["earn"] + ([("Overtime", p["ot_amt"])] if p["ot_amt"] else [])
    ded = ([(f"Absent ({show_num(p['absent'])} day{'s' if p['absent'] != 1 else ''})", p["absent_amt"])]
           if p["absent_amt"] else []) + p["deductions"]
    plain_rs = lambda a: rs(a).replace("Rs ", "")  # noqa: E731
    for i in range(max(len(earn), len(ded), 1)):
        if i < len(earn):
            page.text(L + 4, y, earn[i][0][:40], 9)
            page.text(mid - 14, y, plain_rs(earn[i][1]), 9, align="right")
        if i < len(ded):
            page.text(mid + 4, y, ded[i][0][:40], 9)
            page.text(R - 4, y, plain_rs(ded[i][1]), 9, align="right")
        y -= 12
    y -= 2
    page.line(L, y + 8, R, y + 8, 0.5, 0.6)
    absent_and_ded = p["absent_amt"] + p["total_ded"]
    page.text(L + 4, y - 4, "Total earnings", 9, bold=True)
    page.text(mid - 14, y - 4, plain_rs(p["monthly"] + p["ot_amt"]), 9, bold=True, align="right")
    page.text(mid + 4, y - 4, "Total deductions", 9, bold=True)
    page.text(R - 4, y - 4, plain_rs(absent_and_ded), 9, bold=True, align="right")
    y -= 24
    page.text(L + 4, y, f"Net pay: {rs(p['net'])}", 12, bold=True)
    y -= 14
    for ln in wrap(words(p["net"]), R - L - 8, 9):
        page.text(L + 4, y, ln, 9, gray=0.25)
        y -= 12
    y -= 22
    page.line(L, y, L + 170, y, 0.5, 0.4)
    page.line(R - 170, y, R, y, 0.5, 0.4)
    page.text(L, y - 11, "Received by (employee)", 8, gray=0.35)
    page.text(R - 170, y - 11, "Authorised signature", 8, gray=0.35)


def slips_pdf(pr: dict, out: Path, business: str) -> int:
    pages = []
    half = (PAGE_H - 2 * MARGIN) / 2
    for i, p in enumerate(pr["staff"]):
        if i % 2 == 0:
            pages.append(Page())
        page = pages[-1]
        top = PAGE_H - MARGIN - 12 - (i % 2) * half
        draw_slip(page, top, p, pr, business)
        if i % 2 == 0 and i + 1 < len(pr["staff"]):
            page.line(MARGIN, PAGE_H / 2, PAGE_W - MARGIN, PAGE_H / 2, 0.4, 0.75)   # cut here
    write_pdf(pages, out, f"Salary slips {month_name(pr['month'])}")
    return len(pages)


def run(v: dict, today: date) -> Result:
    pr = payroll(v, today)
    business = pdf_text(v.get("business"), "Business name", max_len=60)
    saved = ""
    if clean(v.get("out")):
        for p in pr["staff"]:
            pdf_text(p["name"], f"Name {p['name']!r}")
            pdf_text(p["desig"], f"Designation of {p['name']}")
        out = output_file(v.get("out"), Path.home() / "salary-slips.pdf", ".pdf")
        n = slips_pdf(pr, out, business)
        saved = f"{len(pr['staff'])} slip{'s' if len(pr['staff']) != 1 else ''} saved to {out} ({n} page{'s' if n != 1 else ''})."
    st = pr["staff"]
    tot = {k: sum(p[k] for p in st) for k in ("monthly", "absent_amt", "ot_amt", "gross", "total_ded", "net")}
    rows = [[p["name"], p["desig"], rs(p["monthly"]), show_num(p["absent"]), rs(p["absent_amt"]),
             show_num(p["ot"]), rs(p["ot_amt"]), rs(p["gross"]), rs(p["total_ded"]), rs(p["net"])] for p in st]
    rows.append(["Total", "", rs(tot["monthly"]), "", rs(tot["absent_amt"]), "", rs(tot["ot_amt"]),
                 rs(tot["gross"]), rs(tot["total_ded"]), rs(tot["net"])])
    return Result(
        items=[("Net salaries to pay", rs(tot["net"])),
               ("Month", f"{month_name(pr['month'])}: day rate = monthly pay / {pr['days']} ({pr['basis'].lower()})"),
               ("Staff", str(len(st))),
               ("Pay earned (after absents and overtime)", rs(tot["gross"])),
               ("Deductions (advances, tax, EOBI...)", rs(tot["total_ded"])),
               ("In words", words(tot["net"]))],
        columns=["Name", "Designation", "Monthly pay", "Absent days", "Absent deduction", "Overtime hours",
                 "Overtime pay", "Pay earned", "Deductions", "Net pay"],
        rows=rows,
        note=(saved + " " if saved else "Choose where to save the slips to get a PDF of salary slips. ")
             + "Tax and EOBI amounts are as typed; check them against the current rates.")
