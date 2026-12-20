"""Invoice Generator (desktop) core: a sales invoice worked out line by line and saved as a PDF, offline.

Items are typed one per line as  Description | Qty | Rate  (a tab works too, so rows can be pasted from
Excel). Amount = Qty x Rate, rounded half up to the paisa. Subtotal = sum of the amounts. A discount is
either a percentage of the subtotal ("5%") or rupees ("1500"). Sales tax is a percentage of the subtotal
after discount; the rate is typed by the user (no rate is assumed). Total = subtotal - discount + tax,
also written in words the Pakistani way (lakh, crore). The PDF uses the built-in Helvetica font, so text
must be in English letters (no Urdu script). An amount already received (advance) is taken off the total to
give the balance due, and the due date is the invoice date plus the payment terms in days. Optionally every
invoice is listed in a CSV register, which also gives the next invoice number and refuses a number used
before. Nothing is ever overwritten.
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


from datetime import timedelta

from smallapps_win.files import output_file, remove_partial, write_error_message
from smallapps_win.pdf import text_width
from smallapps_win.spec import Result

REGISTER = ["Invoice no", "Date", "Customer", "Items", "Total", "Received", "Balance due", "Due date", "PDF file"]
MAX_ITEMS = 300
MAX_QTY = 1_000_000
MAX_RATE = 1_000_000_000     # rupees per unit
MAX_TOTAL = 10 ** 12         # rupees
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


def qty(value, n: int) -> Decimal:
    s = clean(value)
    v = number(s, f"Qty on item line {n}", minimum=0, maximum=MAX_QTY)
    if v == 0:
        fail(f"Qty on item line {n} must be greater than 0.")
    d = Decimal(s.replace(",", ""))
    if d != d.quantize(Decimal("0.001")):
        fail(f"Qty on item line {n} can have at most 3 decimals.")
    return d


def items(value) -> list[dict]:
    """'Ceiling fan | 4 | 8,500' lines -> [{desc, qty, rate (paisa), amount (paisa)}]."""
    lines = [ln for ln in str(value or "").splitlines() if ln.strip()]
    if not lines:
        fail("Type the items, one per line: Description | Qty | Rate, e.g. Ceiling fan 56\" | 4 | 8500.")
    if len(lines) > MAX_ITEMS:
        fail(f"An invoice can have at most {MAX_ITEMS} items.")
    out = []
    for n, ln in enumerate(lines, 1):
        parts = [p.strip() for p in re.split(r"\s*[|\t]\s*", ln.strip())]
        if len(parts) != 3:
            fail(f"Item line {n} \"{clean(ln)}\" should be Description | Qty | Rate (use | between them).")
        desc = pdf_text(parts[0], f"Description on item line {n}", required=True, max_len=200)
        q = qty(parts[1], n)
        r = money(parts[2], f"Rate on item line {n}", allow_zero=True)
        if r > MAX_RATE * 100:
            fail(f"Rate on item line {n} must be at most Rs {MAX_RATE:,}.")
        amt = int((q * r).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        out.append({"desc": desc, "qty": q, "rate": r, "amount": amt})
    return out


def show_qty(q: Decimal) -> str:
    s = f"{q:,.3f}".rstrip("0").rstrip(".")
    return s


def percent(value, label: str, maximum: float) -> Decimal:
    s = clean(value).rstrip("%").strip()
    if not s:
        return Decimal(0)
    number(s, label, minimum=0, maximum=maximum)
    d = Decimal(s.replace(",", ""))
    if d != d.quantize(Decimal("0.01")):
        fail(f"{label} can have at most 2 decimals.")
    return d


def of(paisa: int, pct: Decimal) -> int:
    return int((Decimal(paisa) * pct / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def totals(lines: list[dict], discount_text, tax_text) -> dict:
    sub = sum(x["amount"] for x in lines)
    dt = clean(discount_text)
    if dt.endswith("%"):
        dpct = percent(dt, "Discount (%)", 100)
        disc, dlabel = of(sub, dpct), f"Discount ({dpct.normalize():f}%)"
    elif dt:
        disc, dlabel = money(dt, "Discount (Rs)", allow_zero=True), "Discount"
    else:
        disc, dlabel = 0, "Discount"
    if disc > sub:
        fail(f"The discount of {rs(disc)} is more than the subtotal of {rs(sub)}.")
    tpct = percent(tax_text, "Sales tax (%)", 100)
    tax = of(sub - disc, tpct)
    total = sub - disc + tax
    if total > MAX_TOTAL * 100:
        fail(f"The total is more than Rs {MAX_TOTAL:,}. Check the quantities and rates.")
    return {"sub": sub, "disc": disc, "dlabel": dlabel, "tpct": tpct, "tax": tax, "total": total}


# ---------- a small PDF writer (Helvetica, A4, several pages) ----------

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
            b"<< /Title (" + _esc(title) + b") /Producer (smallApps Invoice Generator) >>"]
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


def layout(q: dict) -> list[Page]:
    """The invoice drawn on as many A4 pages as the items need."""
    L, R = MARGIN, PAGE_W - MARGIN
    cols = {"no": L + 4, "desc": L + 30, "qty": R - 190, "rate": R - 100, "amt": R - 4}
    desc_w = cols["qty"] - 50 - cols["desc"]
    pages: list[Page] = []

    def new_page(first: bool) -> tuple[Page, float]:
        p = Page()
        pages.append(p)
        y = PAGE_H - MARGIN - 14
        if first:
            size = 18   # a long business name gets a smaller font so it never runs into INVOICE
            while size > 10 and text_width(q["business"], size) * 1.04 > R - L - 180:
                size -= 1
            p.text(L, y, q["business"] or "", size, bold=True)
            p.text(R, y, "INVOICE", 18, bold=True, align="right", gray=0.25)
            yy = y - 16
            for ln in q["business_details"].splitlines():
                p.text(L, yy, ln, 9, gray=0.3)
                yy -= 12
            yr = y - 18
            for a, b in (("Invoice no:", q["no"]), ("Date:", show_date(q["date"])), ("Due date:", q["due_text"])):
                p.text(R - 105, yr, a, 9, gray=0.3)
                p.text(R, yr, b, 9, bold=True, align="right")
                yr -= 13
            y = min(yy, yr) - 14
            p.text(L, y, "Bill to:", 9, gray=0.3)
            y -= 14
            p.text(L, y, q["customer"], 12, bold=True)
            y -= 13
            for ln in q["customer_details"].splitlines():
                p.text(L, y, ln, 9, gray=0.2)
                y -= 12
            if q["reference"]:
                y -= 6
                p.text(L, y, "Reference: " + q["reference"], 10, bold=True)
                y -= 6
            y -= 16
        else:
            p.text(L, y, f"{q['business'] or 'Invoice'} - invoice {q['no']} (continued)", 10, bold=True)
            y -= 24
        p.box(L, y - 6, R - L, 20)
        for k, label, align in (("no", "#", "left"), ("desc", "Description", "left"), ("qty", "Qty", "right"),
                                ("rate", "Rate (Rs)", "right"), ("amt", "Amount (Rs)", "right")):
            p.text(cols[k], y, label, 9, bold=True, align=align)
        return p, y - 22

    def money_plain(paisa: int) -> str:
        return rs(paisa).replace("Rs ", "")

    page, y = new_page(True)
    bottom = MARGIN + 40
    for n, it in enumerate(q["items"], 1):
        lines = wrap(it["desc"], desc_w, 10)
        need = 14 * len(lines) + 4
        if y - need < bottom:
            page, y = new_page(False)
        page.text(cols["no"], y, str(n), 10)
        for i, ln in enumerate(lines):
            page.text(cols["desc"], y - 14 * i, ln, 10)
        page.text(cols["qty"], y, show_qty(it["qty"]), 10, align="right")
        page.text(cols["rate"], y, money_plain(it["rate"]), 10, align="right")
        page.text(cols["amt"], y, money_plain(it["amount"]), 10, align="right")
        y -= need
        page.line(L, y + 8, R, y + 8, 0.4, 0.85)
    t = q["totals"]
    rows = [("Subtotal", money_plain(t["sub"]), False)]
    if t["disc"]:
        rows.append((t["dlabel"], "-" + money_plain(t["disc"]), False))
    if t["tpct"]:
        rows.append((f"Sales tax ({t['tpct'].normalize():f}%)", money_plain(t["tax"]), False))
    rows.append(("Total (Rs)", money_plain(t["total"]), True))
    if q["paid"]:
        rows.append(("Received", "-" + money_plain(q["paid"]), False))
        rows.append(("Balance due (Rs)", money_plain(q["balance"]), True))
    words_lines = wrap("Total in words: " + words(t["total"]), R - L, 9)
    pay = [w for ln in q["payment"].splitlines() for w in wrap(ln, R - L - 10, 9)]
    terms = [w for ln in q["terms"].splitlines() for w in wrap(ln, R - L - 10, 9)]
    need = (16 * len(rows) + 12 * len(words_lines) + (14 + 12 * len(pay) if pay else 0)
            + (14 + 12 * len(terms) if terms else 0) + 70)
    if y - need < bottom:
        page, y = new_page(False)
    y -= 6
    for label, value, strong in rows:
        page.text(cols["rate"] - 20, y, label, 10 if not strong else 11, bold=strong, align="right")
        page.text(cols["amt"], y, value, 10 if not strong else 11, bold=strong, align="right")
        if strong:
            page.line(cols["rate"] - 110, y + 14, R, y + 14, 0.8, 0.3)
        y -= 16
    y -= 4
    for ln in words_lines:
        page.text(L, y, ln, 9, gray=0.2)
        y -= 12
    for title, body in (("Payment details", pay), ("Terms", terms)):
        if body:
            y -= 10
            page.text(L, y, title, 10, bold=True)
            y -= 13
            for ln in body:
                page.text(L + 4, y, ln, 9, gray=0.2)
                y -= 12
    y -= 30
    page.text(R, max(y, MARGIN + 20), "Authorised signature: ____________________", 9, align="right", gray=0.3)
    for i, p in enumerate(pages, 1):
        p.text(PAGE_W / 2, MARGIN - 12, f"Invoice {q['no']} - page {i} of {len(pages)}", 8, align="center", gray=0.5)
    return pages


def invoice_no(value) -> str:
    t = clean(value)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9/_-]{0,24}", t):
        fail(f"Invoice number \"{t}\" should be like INV-125 (letters, digits, -, / and _ only).")
    return t


def register_path(value) -> Path | None:
    return book_path(value, must_exist=False) if clean(value) else None


def next_number(reg: list[tuple[int, dict]]) -> str:
    """The register's highest number + 1, keeping its prefix: INV-0009 -> INV-0010. An empty register starts at
    INV-1."""
    best = None
    for _, e in reg:
        m = re.fullmatch(r"(.*?)(\d+)", e["Invoice no"])
        if m and (best is None or int(m[2]) > int(best[2])):
            best = m
    if best is None:
        return "INV-1"
    return f"{best[1]}{str(int(best[2]) + 1).zfill(len(best[2]))}"


def safe_name(s: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", s).strip(" .")[:60] or "invoice"


def run(v: dict, today: date) -> Result:
    lines = items(v.get("items"))
    t = totals(lines, v.get("discount"), v.get("tax"))
    paid = money(v.get("paid"), "Received so far", allow_zero=True, required=False)
    if paid > t["total"]:
        fail(f"Received so far ({rs(paid)}) is more than the invoice total ({rs(t['total'])}).")
    customer = pdf_text(v.get("customer"), "Customer", required=True, max_len=80)
    if customer[:1] in ("=", "+", "@"):
        fail("Customer cannot start with =, + or @ (Excel would treat it as a formula).")
    d = optional_date(v.get("date"), "Invoice date", today)
    days = int(number(clean(v.get("terms_days")) or "0", "Payment due in (days)", minimum=0, maximum=365, integer=True))
    due = d + timedelta(days=days)
    reg_path = register_path(v.get("register"))
    reg = read_book(reg_path, REGISTER) if reg_path and reg_path.is_file() else []
    no = invoice_no(v.get("invoice_no")) if clean(v.get("invoice_no")) else next_number(reg)
    if any(key(e["Invoice no"]) == key(no) for _, e in reg):
        fail(f"Invoice {no} is already in the register. Leave the number empty to use the next one.")
    balance = t["total"] - paid
    q = {"items": lines, "totals": t, "customer": customer, "date": d, "no": no, "paid": paid, "balance": balance,
         "due_text": "On receipt" if days == 0 else show_date(due),
         "customer_details": pdf_text(v.get("customer_details"), "Customer details", multiline=True, max_len=90),
         "business": pdf_text(v.get("business"), "Your business name", max_len=60),
         "business_details": pdf_text(v.get("business_details"), "Your details", multiline=True, max_len=90),
         "reference": pdf_text(v.get("reference"), "Reference", max_len=90),
         "payment": pdf_text(v.get("payment"), "Payment details", multiline=True, max_len=120),
         "terms": pdf_text(v.get("terms"), "Terms", multiline=True, max_len=300)}
    docs = Path.home() / "Documents"
    default_dir = reg_path.parent if reg_path else docs if docs.is_dir() else Path.home()
    out = output_file(v.get("out"), default_dir / safe_name(f"Invoice {no} - {customer}.pdf"), ".pdf")
    pages = layout(q)
    if reg_path:   # the register row is written first and taken out again if the PDF cannot be written
        row = {"Invoice no": no, "Date": show_date(d), "Customer": customer, "Items": str(len(lines)),
               "Total": plain(t["total"]), "Received": plain(paid), "Balance due": plain(balance),
               "Due date": q["due_text"] if days == 0 else show_date(due), "PDF file": out.name}
        existed = reg_path.exists()
        size = reg_path.stat().st_size if existed else 0
        append_row(reg_path, REGISTER, row)
        try:
            write_pdf(pages, out, f"Invoice {no}")
        except Exception:
            try:
                if existed:
                    with open(reg_path, "r+b") as f:
                        f.truncate(size)
                else:
                    reg_path.unlink()
            except OSError:
                pass
            raise
    else:
        write_pdf(pages, out, f"Invoice {no}")
    status = "Paid in full" if balance == 0 else "Part paid" if paid else "Unpaid"
    items_out = [("Invoice", f"{no} for {customer}, {show_date(d)}, due {q['due_text'].lower() if days == 0 else show_date(due)}"),
                 ("Subtotal", rs(t["sub"]))]
    if t["disc"]:
        items_out.append((t["dlabel"], rs(t["disc"])))
    if t["tpct"]:
        items_out.append((f"Sales tax ({t['tpct'].normalize():f}%)", rs(t["tax"])))
    items_out += [("Total", rs(t["total"])), ("Received", rs(paid)), ("Balance due", f"{rs(balance)} ({status})"),
                  ("In words", words(t["total"])),
                  ("Saved as", f"{out} ({len(pages)} page{'s' if len(pages) != 1 else ''})")]
    return Result(items=items_out, columns=["#", "Description", "Qty", "Rate", "Amount"],
                  rows=[[i, x["desc"], show_qty(x["qty"]), rs(x["rate"]), rs(x["amount"])] for i, x in enumerate(lines, 1)],
                  note=("Listed in the register " + reg_path.name + ". " if reg_path else "")
                       + "Rates and tax are as typed; check them before sending.")
