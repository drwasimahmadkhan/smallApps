"""Workshop Job Cards core: repair jobs with the parts fitted, the labour charged and what has been paid.

The book is a CSV file (Date, Job no, Entry, Customer, Phone, Vehicle / item, Description, Qty, Rate, Amount)
that the app adds rows to and that can also be opened in Excel. A "New job" row opens a job card (customer,
vehicle or appliance, the complaint and an optional estimate); later rows with the same job no add:
  Part      Description, Qty x Rate = Amount
  Labour    Description, Qty (hours or jobs) x Rate = Amount
  Discount  Amount taken off the bill
  Payment   Amount received
  Status    Received / In progress / Waiting for parts / Ready / Delivered
Bill = parts + labour - discount; balance = bill - payments. A job is open until it is Delivered. When a
row is read back its Amount is checked against Qty x Rate, so a row edited in Excel cannot give a wrong
bill. The job card can be saved as a PDF to print or hand over. Amounts are kept in whole paisa.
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

from smallapps_win.spec import Result

COLUMNS = ["Date", "Job no", "Entry", "Customer", "Phone", "Vehicle / item", "Description", "Qty", "Rate", "Amount"]
NEW, PART, LABOUR, DISCOUNT, PAYMENT, STATUS = "New job", "Part", "Labour", "Discount", "Payment", "Status"
KINDS = [NEW, PART, LABOUR, DISCOUNT, PAYMENT, STATUS]
STATUSES = ["Received", "In progress", "Waiting for parts", "Ready", "Delivered"]
OPEN, CARD, ALL = "Open jobs", "Job card", "All jobs and totals"
ACTIONS = [OPEN, CARD, ALL] + [f"Add: {k}" for k in KINDS]
MAX_QTY = 100_000
MAX_RATE = 100_000_000


def kind(value) -> str:
    k = key(value)
    for x in KINDS:
        if k == key(x):
            return x
    fail(f"Entry \"{clean(value)}\" should be one of {', '.join(KINDS)}.")


def status(value) -> str:
    k = key(value)
    for x in STATUSES:
        if k == key(x):
            return x
    fail(f"Status \"{clean(value)}\" should be one of {', '.join(STATUSES)}.")


def job_no(value) -> str:
    t = clean(value).upper()
    m = re.fullmatch(r"([A-Z]{0,4})-?(\d{1,7})", t)
    if not m:
        fail(f"Job number \"{clean(value)}\" should be like J-12.")
    return f"{m[1] or 'J'}-{int(m[2])}"


def qty(value, label: str = "Qty") -> Decimal:
    s = clean(value) or "1"
    v = number(s, label, minimum=0, maximum=MAX_QTY)
    if v == 0:
        fail(f"{label} must be greater than 0.")
    d = Decimal(s.replace(",", ""))
    if d != d.quantize(Decimal("0.01")):
        fail(f"{label} can have at most 2 decimals.")
    return d


def line_amount(q: Decimal, rate: int) -> int:
    return int((q * rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def show_qty(q: Decimal) -> str:
    return f"{q:,.2f}".rstrip("0").rstrip(".")


def load(path: Path) -> dict[str, dict]:
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    entries = []
    for n, e in rows:
        entries.append({"row": n, "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf),
                        "no": at_row(n, job_no, e["Job no"]), "kind": at_row(n, kind, e["Entry"]), "e": e})
    entries.sort(key=lambda x: (x["date"], x["row"]))
    jobs: dict[str, dict] = {}
    for x in entries:
        n, e, no, k = x["row"], x["e"], x["no"], x["kind"]
        j = jobs.get(no)
        if k == NEW:
            if j:
                fail(f"Row {n} of the book: job {no} was already opened on row {j['row']}.")
            j = jobs[no] = {"no": no, "row": n, "date": x["date"], "lines": [], "discount": 0, "paid": 0,
                            "status": "Received", "status_date": x["date"],
                            "customer": at_row(n, text, e["Customer"], "Customer", max_len=80),
                            "phone": e["Phone"], "vehicle": at_row(n, text, e["Vehicle / item"], "Vehicle / item",
                                                                    max_len=80),
                            "complaint": e["Description"],
                            "estimate": at_row(n, money, e["Amount"], "Estimate", allow_zero=True, required=False)}
            continue
        if j is None:
            fail(f"Row {n} of the book: job {no} has no New job row before it.")
        if j["status"] == "Delivered" and k in (PART, LABOUR):
            fail(f"Row {n} of the book: job {no} was already delivered on {show_date(j['status_date'])}.")
        if k in (PART, LABOUR):
            desc = at_row(n, text, e["Description"], "Description", max_len=120)
            q = at_row(n, qty, e["Qty"])
            rate = at_row(n, money, e["Rate"], "Rate", allow_zero=True)
            amt = line_amount(q, rate)
            if clean(e["Amount"]) and at_row(n, money, e["Amount"], "Amount", allow_zero=True) != amt:
                fail(f"Row {n} of the book: Amount {e['Amount']} is not Qty {e['Qty']} x Rate {e['Rate']} "
                     f"({plain(amt)}). Correct it in Excel.")
            j["lines"].append({"date": x["date"], "kind": k, "desc": desc, "qty": q, "rate": rate, "amount": amt})
        elif k == DISCOUNT:
            j["discount"] += at_row(n, money, e["Amount"], "Discount")
        elif k == PAYMENT:
            j["paid"] += at_row(n, money, e["Amount"], "Payment")
        else:
            j["status"] = at_row(n, status, e["Description"])
            j["status_date"] = x["date"]
    for j in jobs.values():
        j["parts"] = sum(l["amount"] for l in j["lines"] if l["kind"] == PART)
        j["labour"] = sum(l["amount"] for l in j["lines"] if l["kind"] == LABOUR)
        j["bill"] = j["parts"] + j["labour"] - j["discount"]
        if j["bill"] < 0:
            fail(f"Job {j['no']}: the discount ({rs(j['discount'])}) is more than the parts and labour.")
        j["balance"] = j["bill"] - j["paid"]
    return jobs


def balance_text(p: int) -> str:
    return f"{rs(p)} due" if p > 0 else f"{rs(-p)} paid extra" if p < 0 else "Paid"


def new_row(v: dict, k: str, jobs: dict, today: date) -> dict:
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    row = dict.fromkeys(COLUMNS, "")
    row.update({"Date": show_date(d), "Entry": k})
    raw = clean(v.get("job"))
    if k == NEW:
        top = max((int(re.search(r"\d+$", x)[0]) for x in jobs), default=0)
        no = job_no(raw) if raw else f"J-{top + 1}"
        if no in jobs:
            fail(f"Job {no} already exists. Leave Job no empty for the next number.")
        row.update({"Customer": text(v.get("customer"), "Customer", max_len=80),
                    "Phone": text(v.get("phone"), "Phone", required=False, max_len=30),
                    "Vehicle / item": text(v.get("vehicle"), "Vehicle / item", max_len=80),
                    "Description": text(v.get("description"), "Complaint", required=False, max_len=120)})
        est = money(v.get("amount"), "Estimate", allow_zero=True, required=False)
        row["Amount"] = plain(est) if est else ""
    else:
        if not raw:
            fail("Enter the job number (Open jobs shows it), e.g. J-12.")
        no = job_no(raw)
        if no not in jobs:
            fail(f"There is no job {no} in this book.")
        j = jobs[no]
        if d < j["date"]:
            fail(f"The date {show_date(d)} is before job {no} was opened ({show_date(j['date'])}).")
        if k in (PART, LABOUR):
            if j["status"] == "Delivered":
                fail(f"Job {no} was delivered on {show_date(j['status_date'])}. Open a new job for new work.")
            q = qty(v.get("qty"))
            rate = money(v.get("rate"), "Rate (Rs)", allow_zero=True)
            if rate > MAX_RATE * 100:
                fail(f"The rate is more than Rs {MAX_RATE:,}.")
            row.update({"Description": text(v.get("description"), "Description", max_len=120),
                        "Qty": show_qty(q).replace(",", ""), "Rate": plain(rate), "Amount": plain(line_amount(q, rate))})
        elif k == STATUS:
            row["Description"] = status(v.get("status"))
        else:
            row["Amount"] = plain(money(v.get("amount"), "Amount"))
            row["Description"] = text(v.get("description"), "Description", required=False, max_len=120)
    row["Job no"] = no
    return row


# ---------- the job card as a PDF ----------

def card_pdf(j: dict, out: Path, business: str, details: str, today: date) -> int:
    L, R = MARGIN, PAGE_W - MARGIN
    cols = {"no": L + 4, "desc": L + 26, "type": R - 235, "qty": R - 150, "rate": R - 80, "amt": R - 4}
    pages: list[Page] = []

    def page_head(first: bool) -> tuple[Page, float]:
        p = Page()
        pages.append(p)
        y = PAGE_H - MARGIN - 14
        if first:
            p.text(L, y, business or "Workshop", 16, bold=True)
            p.text(R, y, "JOB CARD", 17, bold=True, align="right", gray=0.25)
            yy = y - 15
            for ln in details.splitlines():
                p.text(L, yy, ln, 9, gray=0.3)
                yy -= 12
            yr = y - 18
            for a, b in (("Job no:", j["no"]), ("Opened:", show_date(j["date"])), ("Status:", j["status"])):
                p.text(R - 110, yr, a, 9, gray=0.3)
                p.text(R, yr, b, 9, bold=True, align="right")
                yr -= 13
            y = min(yy, yr) - 12
            p.text(L, y, f"Customer: {j['customer']}" + (f"   Phone: {j['phone']}" if j["phone"] else ""), 10, bold=True)
            y -= 14
            p.text(L, y, f"Vehicle / item: {j['vehicle']}", 10)
            y -= 14
            if j["complaint"]:
                for ln in wrap("Complaint: " + j["complaint"], R - L, 10):
                    p.text(L, y, ln, 10)
                    y -= 13
            if j["estimate"]:
                p.text(L, y, f"Estimate given: {rs(j['estimate'])}", 9, gray=0.3)
                y -= 13
            y -= 12
        else:
            p.text(L, y, f"Job card {j['no']} (continued)", 10, bold=True)
            y -= 24
        p.box(L, y - 6, R - L, 20)
        for k, label, align in (("no", "#", "left"), ("desc", "Work / part", "left"), ("type", "Type", "left"),
                                ("qty", "Qty", "right"), ("rate", "Rate (Rs)", "right"), ("amt", "Amount (Rs)", "right")):
            p.text(cols[k], y, label, 9, bold=True, align=align)
        return p, y - 22

    plain_rs = lambda a: rs(a).replace("Rs ", "")  # noqa: E731
    page, y = page_head(True)
    for n, l in enumerate(j["lines"], 1):
        lines = wrap(l["desc"], cols["type"] - cols["desc"] - 8, 10)
        need = 14 * len(lines) + 4
        if y - need < MARGIN + 40:
            page, y = page_head(False)
        page.text(cols["no"], y, str(n), 10)
        for i, ln in enumerate(lines):
            page.text(cols["desc"], y - 14 * i, ln, 10)
        page.text(cols["type"], y, l["kind"], 10)
        page.text(cols["qty"], y, show_qty(l["qty"]), 10, align="right")
        page.text(cols["rate"], y, plain_rs(l["rate"]), 10, align="right")
        page.text(cols["amt"], y, plain_rs(l["amount"]), 10, align="right")
        y -= need
        page.line(L, y + 8, R, y + 8, 0.4, 0.85)
    tot = [("Parts", j["parts"]), ("Labour", j["labour"])] + ([("Discount", -j["discount"])] if j["discount"] else []) \
        + [("Bill total", j["bill"]), ("Paid", j["paid"]), ("Balance", j["balance"])]
    if y - (16 * len(tot) + 90) < MARGIN + 30:
        page, y = page_head(False)
    y -= 6
    for label, a in tot:
        strong = label in ("Bill total", "Balance")
        page.text(cols["rate"] - 10, y, label, 10, bold=strong, align="right")
        page.text(cols["amt"], y, plain_rs(a), 10, bold=strong, align="right")
        y -= 16
    for ln in wrap("Bill in words: " + words(j["bill"]), R - L, 9):
        page.text(L, y, ln, 9, gray=0.25)
        y -= 12
    y -= 34
    page.line(L, y, L + 190, y, 0.5, 0.4)
    page.line(R - 190, y, R, y, 0.5, 0.4)
    page.text(L, y - 11, "Customer signature (vehicle received)", 8, gray=0.35)
    page.text(R - 190, y - 11, "For " + (business or "the workshop"), 8, gray=0.35)
    for i, p in enumerate(pages, 1):
        p.text(PAGE_W / 2, MARGIN - 12, f"Job card {j['no']} - printed {show_date(today)} - page {i} of {len(pages)}",
               8, align="center", gray=0.5)
    write_pdf(pages, out, f"Job card {j['no']}")
    return len(pages)


def card(j: dict, today: date) -> Result:
    rows = [[show_date(l["date"]), l["kind"], l["desc"], show_qty(l["qty"]), rs(l["rate"]), rs(l["amount"])]
            for l in j["lines"]]
    return Result(items=[(f"{j['no']} {j['customer']}", balance_text(j["balance"])),
                         ("Vehicle / item", j["vehicle"] + (f" - {j['complaint']}" if j["complaint"] else "")),
                         ("Status", f"{j['status']} since {show_date(j['status_date'])}"),
                         ("Parts", rs(j["parts"])), ("Labour", rs(j["labour"])),
                         ("Bill", rs(j["bill"]) + (f" after {rs(j['discount'])} discount" if j["discount"] else "")
                          + (f" (estimate was {rs(j['estimate'])})" if j["estimate"] else "")),
                         ("Paid", rs(j["paid"]))],
                  columns=["Date", "Type", "Work / part", "Qty", "Rate", "Amount"], rows=rows)


def run(v: dict, today: date) -> Result:
    action = clean(v.get("action")) or OPEN
    if action not in ACTIONS:
        fail("Choose what to do.")
    adding = action.startswith("Add: ")
    path = book_path(v.get("book"), must_exist=not adding)
    jobs = load(path) if path.is_file() else {}
    done, no = "", None
    if adding:
        k = action[5:]
        if k != NEW and not jobs:
            fail("The book has no jobs yet. Start with Add: New job.")
        row = new_row(v, k, jobs, today)
        n = add_checked(path, COLUMNS, row, load, refuse_duplicate=k not in (STATUS,))
        jobs = load(path)
        no = row["Job no"]
        done = f"Added to row {n}: {k} for job {no}. "
    if not jobs:
        fail(f"The book {path.name} has no jobs yet.")
    if action == CARD or adding:
        no = no or (job_no(v.get("job")) if clean(v.get("job")) else None)
        if no is None:
            fail("Enter the job number to see its card, e.g. J-12.")
        if no not in jobs:
            fail(f"There is no job {no} in this book.")
        res = card(jobs[no], today)
        saved = ""
        if action == CARD and clean(v.get("out")):
            j = jobs[no]
            for label, val in (("Customer", j["customer"]), ("Vehicle", j["vehicle"]), ("Complaint", j["complaint"])):
                pdf_text(val, label)
            for l in j["lines"]:
                pdf_text(l["desc"], "Work / part")
            business = pdf_text(v.get("business"), "Workshop name", max_len=60)
            details = pdf_text(v.get("details"), "Workshop details", multiline=True, max_len=90)
            out = output_file(v.get("out"), path.with_name(f"Job card {no}.pdf"), ".pdf")
            pages = card_pdf(j, out, business, details, today)
            saved = f"Job card saved to {out} ({pages} page{'s' if pages != 1 else ''}). "
        res.note = done + saved + "Bill = parts + labour - discount."
        return res
    start, end = date_range(v.get("start"), v.get("end"))
    chosen = [j for j in jobs.values() if in_range(j["date"], start, end)]
    if action == OPEN:
        chosen = [j for j in chosen if j["status"] != "Delivered"]
    chosen.sort(key=lambda j: (j["date"], j["no"]))
    rows = [[j["no"], show_date(j["date"]), j["customer"], j["vehicle"], j["status"], (today - j["date"]).days,
             rs(j["parts"]), rs(j["labour"]), rs(j["bill"]), balance_text(j["balance"])] for j in chosen]
    items = [("Jobs", f"{len(chosen)} {'open' if action == OPEN else 'in total'}"),
             ("Ready to hand over", str(sum(j["status"] == "Ready" for j in chosen))),
             ("Parts billed", rs(sum(j["parts"] for j in chosen))),
             ("Labour billed", rs(sum(j["labour"] for j in chosen))),
             ("Still to collect", rs(sum(j["balance"] for j in chosen if j["balance"] > 0)))]
    late_paid = [j["no"] for j in chosen if j["status"] == "Delivered" and j["balance"] > 0]
    note = done + ("Delivered with money still due: " + ", ".join(late_paid) + ". " if late_paid else "")
    return Result(items=items, columns=["Job", "Opened", "Customer", "Vehicle / item", "Status", "Days",
                                        "Parts", "Labour", "Bill", "Balance"], rows=rows,
                  note=note + "Choose Job card with a job number to see every part and labour line.")
