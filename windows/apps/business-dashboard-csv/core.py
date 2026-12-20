"""Business Dashboard (CSV) core: totals and charts of sales from a sales CSV file.

The file needs a Date and either an Amount (Total, Net amount, ...) or Qty and Rate columns (Amount = Qty x
Rate); an Item (Product, Category) and a Payment (Paid by, Mode) column are used when present. Negative
amounts are returns and reduce the totals. The app works out:
  net sales = all amounts added; gross sales = the positive ones; returns = the negative ones
  average sale = gross sales / number of sales (rows with a positive amount)
  each period's change = (this period - the one before) / the one before, as a percentage
  sales by item, by payment method and by day of the week.
The window shows the figures and the table; the charts are drawn in an HTML dashboard file (bar charts made
of plain SVG, no internet needed) that opens in any browser and prints. It never overwrites a file.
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

import html
from datetime import timedelta
from fractions import Fraction

from smallapps_win.files import (is_write_error, move_no_replace, output_file, remove_partial, unique_path,
                                 write_error_message)
from smallapps_win.spec import Result

PERIODS = ["Month", "Week", "Day"]
MAX_ROWS = 500_000
DATE_COLS = ["date", "sale date", "invoice date", "bill date", "order date", "transaction date"]
AMOUNT_COLS = ["amount", "total", "net amount", "total amount", "sale amount", "invoice amount", "bill amount",
               "sales", "value", "net total", "grand total"]
QTY_COLS = ["qty", "quantity", "units", "qty sold"]
RATE_COLS = ["rate", "price", "unit price", "sale price"]
ITEM_COLS = ["item", "product", "item name", "product name", "description", "category", "item sold"]
PAY_COLS = ["payment", "paid by", "payment method", "mode", "payment mode", "method"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
HTML_TYPES = [("Web page", "*.html"), ("All files", "*.*")]


def find_col(header: list[str], names: list[str]) -> int | None:
    for n in names:
        if n in header:
            return header.index(n)
    return None


def sales_path(value) -> Path:
    t = clean(value).strip('"')
    if not t:
        fail("Choose the sales file (a .csv file, e.g. from the Sales Register or saved from Excel).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".xlsm", ".ods"):
        fail(f"{p.name} is an Excel file. In Excel use Save As, CSV, then choose the CSV.")
    if not p.is_file():
        fail(f"File not found: {p}")
    return p


def signed_money(value, label: str) -> int:
    t = clean(value)
    neg = False
    if t.startswith("(") and t.endswith(")"):
        t, neg = t[1:-1], True
    if t.startswith("-"):
        t, neg = t[1:], True
    p = money(t, label, allow_zero=True)
    return -p if neg else p


def too_wide(n: int, row: list[str], width: int, name: str) -> None:
    """Refuse a row with more cells than the first row has names: almost always an amount typed as 8,400
    without quotes, which the comma splits into 8 and 400 (the amount would silently read as 8)."""
    if len(row) > width:
        fail(f"Row {n} of {name} has {len(row)} values but the first row names only {width} columns. A number "
             f"with a comma, like 8,400, must be in quotes (\"8,400\") or written 8400; Excel's Save As CSV does "
             "this by itself. If the extra column is real, give it a name in the first row.")


def read_sales(path: Path, start, end) -> dict:
    _, body, _ = _read_text(path)
    first = next((ln for ln in body.splitlines() if ln.strip()), "")
    rows = list(csv.reader(io.StringIO(body), delimiter=_delimiter(first)))
    h = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if h is None:
        fail(f"{path.name} is empty.")
    header = [key(c) for c in rows[h]]
    c = {k: find_col(header, names) for k, names in (("date", DATE_COLS), ("amount", AMOUNT_COLS), ("qty", QTY_COLS),
                                                     ("rate", RATE_COLS), ("item", ITEM_COLS), ("pay", PAY_COLS))}
    if c["date"] is None:
        fail(f"{path.name} has no Date column. The first row should name the columns, e.g. Date, Item, Qty, Rate, Amount.")
    if c["amount"] is None and (c["qty"] is None or c["rate"] is None):
        fail(f"{path.name} needs an Amount column (or Qty and Rate columns).")
    body_rows = [(i + 1, r) for i, r in enumerate(rows) if i > h and any(x.strip() for x in r)]
    for n, r in body_rows:
        too_wide(n, r, len(rows[h]), path.name)
    if len(body_rows) > MAX_ROWS:
        fail(f"{path.name} has more than {MAX_ROWS:,} rows, which is more than this app handles.")
    mf = month_first_file([(n, {"Date": r[c["date"]] if c["date"] < len(r) else ""}) for n, r in body_rows], "Date")

    def at(n, fn, *a, **kw):
        try:
            return fn(*a, **kw)
        except InputError as e:
            fail(f"Row {n} of {path.name}: {e}")
    out, skipped = [], 0
    for n, r in body_rows:
        def cell(k):
            j = c[k]
            return r[j] if j is not None and j < len(r) else ""
        d = at(n, parse_date, cell("date"), "Date", month_first=mf)
        if not in_range(d, start, end):
            skipped += 1
            continue
        if c["amount"] is not None and clean(cell("amount")):
            amt = at(n, signed_money, cell("amount"), "Amount")
        elif c["qty"] is not None and c["rate"] is not None:
            q = at(n, lambda x: Fraction(str(number(x, "Qty", minimum=-10 ** 7, maximum=10 ** 7))), clean(cell("qty")))
            rate = at(n, money, cell("rate"), "Rate", allow_zero=True)
            v = q * rate
            amt = int(v + Fraction(1, 2)) if v >= 0 else -int(-v + Fraction(1, 2))
        else:
            fail(f"Row {n} of {path.name}: the amount is empty.")
        out.append({"date": d, "amount": amt, "item": clean(cell("item"))[:60] or "(no item)",
                    "pay": clean(cell("pay"))[:30] or "(not given)"})
    return {"sales": out, "skipped": skipped, "has_item": c["item"] is not None, "has_pay": c["pay"] is not None}


def period_of(d: date, by: str) -> tuple:
    if by == "Month":
        return (d.year, d.month), f"{MONTHS[d.month - 1].title()} {d.year}"
    if by == "Week":
        monday = d - timedelta(days=d.weekday())
        return monday, f"Week of {show_date(monday)}"
    return d, show_date(d)


def all_periods(first: date, last: date, by: str) -> list[tuple]:
    """Every period from the first sale to the last, so a month with no sales shows as 0, not missing."""
    out, d = [], first
    while d <= last:
        k = period_of(d, by)
        if not out or out[-1][0] != k[0]:
            out.append(k)
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1) if by == "Month" else \
            d + timedelta(days=7 - d.weekday()) if by == "Week" else d + timedelta(days=1)
        if len(out) > 5000:
            fail("The sales cover too many periods to chart. Choose Month, or a shorter date range.")
    return out


def change(cur: int, prev: int | None) -> str:
    if prev is None:
        return ""
    if prev <= 0:
        return "n/a"
    x = Fraction(cur - prev) * 100 / prev   # exact, then rounded half up to 2 decimals
    sign = "-" if x < 0 else "+"
    hundredths = int(abs(x) * 100 + Fraction(1, 2))
    return f"{sign}{hundredths // 100:,}.{hundredths % 100:02d}%"


def totals(sales: list[dict], field: str) -> list[tuple[str, int, int]]:
    t: dict[str, list] = {}
    for s in sales:
        k = key(s[field])
        if k not in t:
            t[k] = [s[field], 0, 0]
        t[k][1] += s["amount"]
        t[k][2] += s["amount"] > 0
    return sorted(((n, a, c) for n, a, c in t.values()), key=lambda x: (-x[1], key(x[0])))


# ---------- the HTML dashboard with SVG bar charts ----------

def svg_bars(labels: list[str], values: list[int], horizontal: bool = False, width: int = 900) -> str:
    """A bar chart in plain SVG. Values are paisa; negative bars (returns) are drawn red below the line."""
    if not values:
        return "<p>No data.</p>"
    hi, lo = max(max(values), 0), min(min(values), 0)
    span = (hi - lo) or 1
    esc = html.escape
    if horizontal:
        row, left, right = 26, 200, 120
        h = row * len(values) + 10
        zero = left + (width - left - right) * (-lo) / span
        out = [f'<svg viewBox="0 0 {width} {h}" width="100%" role="img">']
        for i, (lab, v) in enumerate(zip(labels, values)):
            y = 5 + i * row
            w = (width - left - right) * abs(v) / span
            x = zero if v >= 0 else zero - w
            out.append(f'<text x="{left - 8}" y="{y + 16}" text-anchor="end" class="l">{esc(lab[:32])}</text>'
                       f'<rect x="{x:.1f}" y="{y + 3}" width="{max(w, 1):.1f}" height="{row - 8}" '
                       f'class="{"neg" if v < 0 else "bar"}"><title>{esc(lab)}: {esc(rs(v))}</title></rect>'
                       f'<text x="{(x + w if v >= 0 else zero) + 6:.1f}" y="{y + 16}" class="v">{esc(rs(v))}</text>')
        out.append("</svg>")
        return "".join(out)
    top, bottom, left = 20, 60, 10
    h = 300
    n = len(values)
    slot = (width - left * 2) / n
    zero = top + (h - top - bottom) * hi / span
    out = [f'<svg viewBox="0 0 {width} {h}" width="100%" role="img">',
           f'<line x1="{left}" y1="{zero:.1f}" x2="{width - left}" y2="{zero:.1f}" class="axis"/>']
    step = max(1, n // 24)   # at most about 24 labels under the bars
    for i, (lab, v) in enumerate(zip(labels, values)):
        bh = (h - top - bottom) * abs(v) / span
        x = left + i * slot + slot * 0.15
        y = zero - bh if v >= 0 else zero
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{slot * 0.7:.1f}" height="{max(bh, 0.5):.1f}" '
                   f'class="{"neg" if v < 0 else "bar"}"><title>{esc(lab)}: {esc(rs(v))}</title></rect>')
        if i % step == 0:
            out.append(f'<text x="{x + slot * 0.35:.1f}" y="{h - bottom + 16}" text-anchor="end" class="l" '
                       f'transform="rotate(-35 {x + slot * 0.35:.1f} {h - bottom + 16})">{esc(lab)}</text>')
    out.append("</svg>")
    return "".join(out)


def dashboard_html(title: str, kpis: list[tuple[str, str]], charts: list[tuple[str, str]], table: tuple) -> str:
    esc = html.escape
    cols, rows = table
    kp = "".join(f'<div class="k"><div class="kl">{esc(a)}</div><div class="kv">{esc(b)}</div></div>' for a, b in kpis)
    ch = "".join(f"<section><h2>{esc(t)}</h2>{svg}</section>" for t, svg in charts)
    tb = ("<table><tr>" + "".join(f"<th>{esc(c)}</th>" for c in cols) + "</tr>" +
          "".join("<tr>" + "".join(f"<td>{esc(str(x))}</td>" for x in r) + "</tr>" for r in rows) + "</table>")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{esc(title)}</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#1d2433;background:#f6f7fb}}
h1{{margin:0 0 4px}} .sub{{color:#5d6679;margin-bottom:16px}}
.ks{{display:flex;flex-wrap:wrap;gap:12px;margin-bottom:16px}}
.k{{background:#fff;border:1px solid #e3e7ef;border-radius:8px;padding:10px 14px;min-width:160px}}
.kl{{color:#5d6679;font-size:12px}} .kv{{font-size:20px;font-weight:600}}
section{{background:#fff;border:1px solid #e3e7ef;border-radius:8px;padding:12px 16px;margin-bottom:16px}}
h2{{font-size:16px;margin:4px 0 8px}} .bar{{fill:#3554d1}} .neg{{fill:#b42318}} .axis{{stroke:#9aa3b5}}
.l{{font-size:12px;fill:#5d6679}} .v{{font-size:12px;fill:#1d2433}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{border-bottom:1px solid #e3e7ef;padding:4px 8px;text-align:left}}
@media print{{body{{background:#fff}} section{{break-inside:avoid}}}}
</style></head><body>
<h1>{esc(title)}</h1><div class="sub">Made with smallApps Business Dashboard (CSV)</div>
<div class="ks">{kp}</div>{ch}<section><h2>By period</h2>{tb}</section>
</body></html>
"""


def run(v: dict) -> Result:
    path = sales_path(v.get("file"))
    by = clean(v.get("period")) or PERIODS[0]
    if by not in PERIODS:
        fail("Choose Month, Week or Day.")
    top_n = int(number(clean(v.get("top")) or "10", "Top items to show", minimum=1, maximum=50, integer=True))
    start, end = date_range(v.get("start"), v.get("end"))
    data = read_sales(path, start, end)
    sales = data["sales"]
    if not sales:
        fail(f"No sales in {path.name}" + (" between those dates." if start or end else "."))
    first, last = min(s["date"] for s in sales), max(s["date"] for s in sales)
    per: dict = {}
    for s in sales:
        k, _ = period_of(s["date"], by)
        p = per.setdefault(k, [0, 0, 0])  # net (returns taken off), number of sales, sales before returns
        p[0] += s["amount"]
        p[1] += s["amount"] > 0
        p[2] += max(s["amount"], 0)
    periods = all_periods(first, last, by)
    net = sum(s["amount"] for s in sales)
    gross = sum(s["amount"] for s in sales if s["amount"] > 0)
    returns = -sum(s["amount"] for s in sales if s["amount"] < 0)
    count = sum(1 for s in sales if s["amount"] > 0)
    rows, prev = [], None
    for k, label in periods:
        amt, n, gross_k = per.get(k, [0, 0, 0])
        # average sale = sales before returns / number of sales, as the Average sale at the top
        rows.append([label, rs(amt), n, rs(int(Fraction(gross_k, n) + Fraction(1, 2))) if n else "",
                     change(amt, prev)])
        prev = amt
    best = max(periods, key=lambda p: (per.get(p[0], [0])[0], p[0]))
    items_tot = totals(sales, "item")
    pay_tot = totals(sales, "pay")
    dow = [0] * 7
    for s in sales:
        dow[s["date"].weekday()] += s["amount"]
    avg = int(Fraction(gross, count) + Fraction(1, 2)) if count else 0
    kpis = [("Net sales", rs(net)), ("Sales", f"{count:,}"), ("Average sale", rs(avg)),
            (f"Best {by.lower()}", f"{best[1]} ({rs(per.get(best[0], [0])[0])})"),
            ("Returns", rs(returns)), ("Period", f"{show_date(first)} to {show_date(last)}")]
    if data["has_item"]:
        kpis.append(("Top item", f"{items_tot[0][0]} ({rs(items_tot[0][1])})"))
    saved = ""
    if v.get("save", True):
        charts = [(f"Sales by {by.lower()}", svg_bars([l for _, l in periods], [per.get(k, [0])[0] for k, _ in periods]))]
        if data["has_item"]:
            top = items_tot[:top_n]
            charts.append((f"Top {len(top)} items", svg_bars([n for n, _, _ in top], [a for _, a, _ in top], True)))
        if data["has_pay"]:
            charts.append(("By payment method", svg_bars([n for n, _, _ in pay_tot], [a for _, a, _ in pay_tot], True)))
        charts.append(("By day of the week", svg_bars(DAYS, dow, True)))
        page = dashboard_html(f"Sales dashboard: {path.stem}", kpis, charts,
                              (["Period", "Net sales", "Sales", "Average sale", "Change"], rows))
        out = output_file(v.get("out"), path.with_name(f"{path.stem} dashboard.html"), ".html")
        tmp = unique_path(out.with_name(out.name + ".part"))  # never over a file of that name
        try:
            tmp.write_bytes(page.encode("utf-8"))
            move_no_replace(tmp, out)  # never replaces a file that appeared at `out` meanwhile
        except FileExistsError:
            remove_partial(tmp)
            fail(f"A file named {out.name} appeared while the dashboard was being saved, so it was left as it is. "
                 "Run again.")
        except OSError as e:
            remove_partial(tmp)
            fail(write_error_message(out, e) if is_write_error(e) else f"Cannot write {out} ({e}).")
        saved = f"Charts saved to {out}: open it in a browser (it prints too). "
    notes = [saved or "Tick Save the dashboard to get the charts as a web page. "]
    if data["skipped"]:
        notes.append(f"{data['skipped']} row(s) outside the dates were left out. ")
    notes.append("Change compares each period with the one before it.")
    return Result(items=kpis, columns=[by, "Net sales", "Sales", "Average sale", "Change"], rows=rows,
                  note="".join(notes))
