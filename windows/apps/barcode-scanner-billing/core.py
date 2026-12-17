"""Barcode Scanner Billing core: scan items into a bill, with totals, change and a receipt.

A USB barcode scanner works as a keyboard: it types the code and presses Enter. So the scans are simply lines of
codes in a text box, one per item scanned. "3*CODE" (or "3 x CODE") adds three at once and "-CODE" takes one
back off (a wrong scan). Codes are looked up in the shop's product file, a CSV with Barcode, Name and Price
columns that the shop keeps (Excel can make it). Numeric codes are matched as GTIN-14 (the GS1 rule), so a
13-digit scan with a leading 0 matches the 12-digit UPC code of the same item, and so does a code whose leading
0 Excel dropped.

Unknown codes stop the bill instead of being left out, so a customer is never undercharged without the cashier
knowing; for numeric EAN-13, UPC-A and EAN-8 codes the GS1 check digit says whether it was probably a misread.

Money is kept in whole paisa. Discount (percent or rupees) comes off first, then sales tax at the rate typed is
added on the rest (the rate is an input: check the rate that applies to your shop), then the total can be
rounded to the nearest rupee. Saving adds one row per bill to a sales book CSV; old rows are never changed.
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


# ---------- the bill ----------
from datetime import datetime  # noqa: E402

from smallapps_win.spec import Result  # noqa: E402

PRODUCT_COLUMNS = ["Barcode", "Name", "Price"]
SALES_COLUMNS = ["Date", "Time", "Bill", "Items", "Quantity", "Subtotal", "Discount", "Tax", "Rounding", "Total",
                 "Cash", "Change", "Details"]
MAX_LINES = 2000
MAX_QTY = 9999
MAX_PRODUCTS = 100_000
RECEIPT_WIDTH = 40
_QTY = re.compile(r"(\d{1,6})\s*[*xX\u00d7]\s*(\S.*)")


def check_digit_ok(code: str) -> bool | None:
    """GS1 check digit of an EAN-8, UPC-A (12), EAN-13 or GTIN-14 code; None when the code is not one of those."""
    if not code.isdigit() or len(code) not in (8, 12, 13, 14):
        return None
    digits = [int(c) for c in code]
    body, check = digits[:-1], digits[-1]
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check


def norm_code(value) -> str:
    return "".join(str(value or "").split())


def match_key(code: str) -> str:
    """Numeric codes are compared as GTIN-14 (left-padded with zeros, the GS1 rule), so 036000291452 (UPC-A),
    0036000291452 (the same as EAN-13) and 36000291452 (Excel dropped the leading 0) are one product."""
    return code.zfill(14) if code.isdigit() and len(code) <= 14 else code


def load_products(path: Path) -> dict[str, tuple[str, int]]:
    if not path.is_file():
        fail(f"Product file not found: {path}")
    rows = read_book(path, PRODUCT_COLUMNS)
    out: dict[str, tuple[str, int]] = {}
    first_row: dict[str, int] = {}
    seen: dict[str, str] = {}
    for n, e in rows:
        code = norm_code(e["Barcode"])
        if not code:
            fail(f"Row {n} of the product file has no barcode.")
        if re.fullmatch(r"\d+(\.\d+)?[eE]\+\d+", code):
            fail(f"Row {n} of the product file: the barcode {code} was changed by Excel into a number. In Excel, "
                 "format the Barcode column as Text and type the codes again (then save as CSV).")
        if len(code) > 64:
            fail(f"Row {n} of the product file: the barcode is too long.")
        try:
            name = text(e["Name"], "Name")
            p = money(e["Price"], "Price", allow_zero=True)
        except InputError as err:
            fail(f"Row {n} of the product file: {err}")
        k = match_key(code)
        if k in seen:
            same = code if seen[k] == code else f"{seen[k]} / {code}"
            fail(f"The barcode {same} is in the product file twice (rows {first_row[seen[k]]} and {n}). Keep one.")
        seen[k] = code
        out[code] = (name, p)
        first_row[code] = n
        if len(out) > MAX_PRODUCTS:
            fail(f"The product file has more than {MAX_PRODUCTS:,} products.")
    if not out:
        fail(f"{path.name} has no products yet. Its first row should be: Barcode, Name, Price.")
    return out


def lookup(code: str, products: dict, index: dict[str, str]) -> str | None:
    """The product file's code for a scanned code; index is {match_key(code): code} of the product file."""
    return code if code in products else index.get(match_key(code))


def parse_scans(text_value: str, products: dict) -> list[tuple[str, int]]:
    """[(product code, +qty or -qty)] in scan order. Unknown codes and bad lines stop with every problem listed."""
    lines = str(text_value or "").splitlines()
    if len(lines) > MAX_LINES:
        fail(f"At most {MAX_LINES:,} scans in one bill.")
    out, problems = [], []
    index = {match_key(c): c for c in products}
    for i, raw in enumerate(lines, 1):
        t = raw.strip()
        if not t:
            continue
        sign = 1
        if t.startswith("-"):
            sign, t = -1, t[1:].strip()
        qty = 1
        m = _QTY.fullmatch(t)
        if m:
            qty, t = int(m.group(1)), m.group(2)
            if not 1 <= qty <= MAX_QTY:
                problems.append(f"line {i}: quantity {qty} should be 1 to {MAX_QTY:,}")
                continue
        code = norm_code(t)
        hit = lookup(code, products, index)
        if hit is None:
            ok = check_digit_ok(code)
            hint = " (its check digit is wrong: probably a misread, scan it again)" if ok is False else ""
            problems.append(f"line {i}: {code} is not in the product file{hint}")
            continue
        out.append((hit, sign * qty))
    if problems:
        shown = problems[:15] + ([f"... and {len(problems) - 15} more"] if len(problems) > 15 else [])
        fail("The bill was not made. Fix these scans (or add the items to the product file):\n" + "\n".join(shown))
    if not out:
        fail("Scan or type at least one barcode (one per line).")
    return out


def bill_lines(scans: list[tuple[str, int]], products: dict) -> list[list]:
    qty: dict[str, int] = {}
    for code, q in scans:
        qty[code] = qty.get(code, 0) + q
        if qty[code] < 0:
            fail(f"{products[code][0]} ({code}) is taken off more times than it was scanned.")
    lines = []
    for code, q in qty.items():
        if q == 0:
            continue
        if q > MAX_QTY:
            fail(f"{products[code][0]}: {q} is more than {MAX_QTY:,} of one item.")
        name, p = products[code]
        lines.append([name, code, q, p, p * q])
    if not lines:
        fail("Every scanned item was taken off again, so the bill is empty.")
    return lines


def half_up(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def discount_of(value, subtotal: int) -> tuple[int, str]:
    t = clean(value)
    if not t:
        return 0, ""
    if t.endswith("%"):
        pct = number(t[:-1].strip(), "Discount (%)", minimum=0, maximum=100)
        return half_up(Decimal(subtotal) * Decimal(str(pct)) / 100), f"{Decimal(str(pct)).normalize():f}%"
    d = money(t, "Discount", allow_zero=True)
    if d > subtotal:
        fail(f"The discount {rs(d)} is more than the bill ({rs(subtotal)}).")
    return d, ""


def totals(lines: list[list], discount_text, tax_text, round_off: bool, cash_text) -> dict:
    subtotal = sum(l[4] for l in lines)
    if subtotal > MAX_AMOUNT * 100:
        fail(f"The bill comes to more than Rs {MAX_AMOUNT:,}. Check the quantities and the prices in the product file.")
    disc, pct = discount_of(discount_text, subtotal)
    rate = number(clean(tax_text) or 0, "Sales tax (%)", minimum=0, maximum=100)
    taxable = subtotal - disc
    tax = half_up(Decimal(taxable) * Decimal(str(rate)) / 100)
    exact = taxable + tax
    total = half_up(Decimal(exact) / 100) * 100 if round_off else exact
    cash = money(cash_text, "Cash received", allow_zero=True, required=False) if clean(cash_text) else None
    if cash is not None and cash < total:
        fail(f"Cash received {rs(cash)} is less than the total {rs(total)} (short by {rs(total - cash)}).")
    return {"subtotal": subtotal, "discount": disc, "pct": pct, "rate": rate, "tax": tax, "rounding": total - exact,
            "total": total, "cash": cash, "change": None if cash is None else cash - total,
            "items": len(lines), "qty": sum(l[2] for l in lines)}


def pieces(n: int) -> str:
    return f"{n:,} piece{'' if n == 1 else 's'}"


def money_col(paisa: int) -> str:
    return rs(paisa).replace("Rs ", "")


def receipt(lines: list[list], t: dict, shop: str, bill_no: str, now: datetime) -> str:
    w = RECEIPT_WIDTH
    out = []
    if shop:
        out.append(shop[:w].center(w).rstrip())
    out.append(f"Bill {bill_no}".ljust(w - 17) + now.strftime("%d-%m-%Y %H:%M"))
    out.append("-" * w)
    for name, code, q, p, amount in lines:
        out.append(name[:w])
        left = f"  {q} x {money_col(p)}"
        out.append(left + money_col(amount).rjust(w - len(left)))
    out.append("-" * w)

    def row(label, paisa):
        out.append(label + money_col(paisa).rjust(w - len(label)))

    row("Subtotal", t["subtotal"])
    if t["discount"]:
        row(f"Discount {t['pct']}".rstrip(), -t["discount"])
    if t["tax"]:
        row(f"Sales tax {Decimal(str(t['rate'])).normalize():f}%", t["tax"])
    if t["rounding"]:
        row("Rounding", t["rounding"])
    out.append("=" * w)
    row("TOTAL Rs", t["total"])
    if t["cash"] is not None:
        row("Cash", t["cash"])
        row("Change", t["change"])
    out.append(f"{t['items']} item{'' if t['items'] == 1 else 's'}, {pieces(t['qty'])}".center(w).rstrip())
    return "\n".join(out) + "\n"


def next_bill(path: Path | None) -> int:
    if path is None or not path.is_file():
        return 1
    nums = []
    for n, e in read_book(path, SALES_COLUMNS):
        b = clean(e["Bill"])
        if not b.isdigit():
            fail(f"Row {n} of the sales book: bill number \"{b}\" should be a whole number.")
        nums.append(int(b))
    return max(nums, default=0) + 1


def check_sales(path: Path) -> None:
    next_bill(path)


def run(v: dict, now: datetime) -> Result:
    pv = clean(v.get("products")).strip('"')
    if not pv:
        fail("Choose the product file (a CSV with Barcode, Name and Price columns).")
    ppath = Path(pv)
    if ppath.suffix.lower() in (".xlsx", ".xls", ".xlsm"):
        fail(f"{ppath.name} is an Excel file. In Excel use Save As, CSV, and choose the .csv file.")
    products = load_products(ppath)
    lines = bill_lines(parse_scans(v.get("scans"), products), products)
    t = totals(lines, v.get("discount"), v.get("tax"), bool(v.get("round")), v.get("cash"))
    shop = text(v.get("shop"), "Shop name", required=False, max_len=RECEIPT_WIDTH)
    sales = None
    if clean(v.get("sales")):
        sales = book_path(v.get("sales"), must_exist=False)
    bill = next_bill(sales)
    note = "Not saved: choose a sales book and tick Save to keep a record of this bill."
    if v.get("save"):
        if sales is None:
            fail("Choose the sales book file to save the bill in (type a new name to start one).")
        details = "; ".join(f"{q} x {name}" for name, code, q, p, a in lines)
        if len(details) > 2000:
            details = details[:1997] + "..."
        row = {"Date": show_date(now.date()), "Time": now.strftime("%H:%M"), "Bill": str(bill),
               "Items": str(t["items"]), "Quantity": str(t["qty"]), "Subtotal": plain(t["subtotal"]),
               "Discount": plain(t["discount"]), "Tax": plain(t["tax"]), "Rounding": plain(t["rounding"]),
               "Total": plain(t["total"]), "Cash": "" if t["cash"] is None else plain(t["cash"]),
               "Change": "" if t["change"] is None else plain(t["change"]), "Details": details}
        n = add_checked(sales, SALES_COLUMNS, row, check_sales, refuse_duplicate=False)
        note = f"Saved as bill {bill} in row {n} of {sales.name}. Clear the scans for the next customer."
    items = [("Total", rs(t["total"])), ("Items", f"{t['items']} ({pieces(t['qty'])})"),
             ("Subtotal", rs(t["subtotal"]))]
    if t["discount"]:
        items.append((f"Discount {t['pct']}".rstrip(), rs(t["discount"])))
    if t["tax"]:
        items.append((f"Sales tax {Decimal(str(t['rate'])).normalize():f}%", rs(t["tax"])))
    if t["rounding"]:
        items.append(("Rounding", ("+" if t["rounding"] > 0 else "-") + rs(abs(t["rounding"]))))
    if t["cash"] is not None:
        items.append(("Change to give", rs(t["change"])))
    return Result(items=items, text=receipt(lines, t, shop, str(bill) if v.get("save") else "(not saved)", now),
                  columns=["Item", "Barcode", "Qty", "Price", "Amount"],
                  rows=[[name, code, q, rs(p), rs(a)] for name, code, q, p, a in lines], note=note)
