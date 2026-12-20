"""GST/Sales Tax Report core: the sales tax due on a period's sales, worked out from a sales CSV file.

Each row of the file is one sale (or invoice) with a Date and an Amount; the file may also give each row's
tax rate, the tax already charged, and the buyer's NTN/STRN. Amounts either include the tax or are before
tax (an input):
  amount includes tax   value = amount x 100 / (100 + rate), tax = amount - value
  amount before tax     value = amount, tax = amount x rate / 100
Tax is rounded half up to the paisa on each row (as each invoice shows it) and the totals are added from the
rows. When the file has its own tax column that tax is used, and rows where it differs from the rate by more
than Re 1 are counted so they can be checked. Further tax (an extra rate charged on sales to buyers without
an NTN/STRN) is worked out only when its rate is given and the file says who is registered. Negative
amounts are returns or credit notes and reduce the totals. Input tax paid on purchases can be typed to get
the net tax payable (or the amount carried forward). Rates are inputs with example defaults: they change,
so check the current ones; this is a working summary, not a filed return.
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

from fractions import Fraction

from smallapps_win.spec import Result

INCLUSIVE, EXCLUSIVE = "Amounts include sales tax", "Amounts are before tax"
MODES = [INCLUSIVE, EXCLUSIVE]
GROUPS = ["Month", "Tax rate", "Registered / unregistered buyer"]
MAX_ROWS = 200_000
MAX_RATE = 100
DATE_COLS = ["date", "invoice date", "sale date", "bill date", "voucher date"]
AMOUNT_COLS = ["amount", "total", "total amount", "invoice amount", "invoice total", "net amount", "sale amount",
               "sales", "value", "bill amount", "gross amount"]
RATE_COLS = ["tax rate", "gst rate", "sales tax rate", "st rate", "rate of tax", "tax %", "gst %", "rate %", "gst rate %",
             "tax rate %"]
TAX_COLS = ["sales tax", "gst", "tax", "tax amount", "gst amount", "sales tax amount", "st amount"]
NTN_COLS = ["buyer ntn", "ntn", "strn", "buyer strn", "customer ntn", "ntn/strn", "buyer ntn/strn", "cnic/ntn",
            "registration no", "buyer registration no"]
REG_COLS = ["registered", "buyer registered", "registered buyer", "filer"]
YES = {"yes", "y", "registered", "true", "1", "filer", "active"}
NO = {"no", "n", "unregistered", "false", "0", "non-filer", "nonfiler", "non filer", ""}


def find_col(header: list[str], names: list[str]) -> int | None:
    for n in names:
        if n in header:
            return header.index(n)
    return None


def sales_path(value) -> Path:
    t = clean(value).strip('"')
    if not t:
        fail("Choose the sales file (a .csv file, e.g. saved from Excel or from the Sales Register).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".xlsm", ".ods"):
        fail(f"{p.name} is an Excel file. In Excel use Save As, CSV, then choose the CSV.")
    if not p.is_file():
        fail(f"File not found: {p}")
    return p


def percent(value, label: str, *, default: Fraction | None = None) -> Fraction:
    s = clean(value).rstrip("%").strip()
    if not s:
        if default is None:
            fail(f"Enter the {label.lower()}.")
        return default
    if key(s) in ("exempt", "zero", "zero rated", "zero-rated", "nil"):
        return Fraction(0)
    n = number(s, label, minimum=0, maximum=MAX_RATE)
    f = Fraction(s.replace(",", ""))
    if f * 100 != int(f * 100):
        fail(f"{label} can have at most 2 decimals.")
    return f


def signed_money(value, label: str) -> int:
    """'1,180', '-500' or '(500)' (a return) -> paisa with its sign."""
    t = clean(value)
    neg = False
    if t.startswith("(") and t.endswith(")"):
        t, neg = t[1:-1], True
    if t.startswith("-"):
        t, neg = t[1:], True
    p = money(t, label, allow_zero=True)
    return -p if neg else p


def round_paisa(x: Fraction) -> int:
    """Half up, away from zero for returns, so a return exactly undoes its sale."""
    if x < 0:
        return -round_paisa(-x)
    return int(x + Fraction(1, 2))


def show_rate(r: Fraction) -> str:
    return f"{float(r):g}%"


def read_sales(path: Path, mode: str, default_rate: Fraction, further: Fraction, start, end) -> dict:
    raw, body, _ = _read_text(path)
    first = next((ln for ln in body.splitlines() if ln.strip()), "")
    rows = list(csv.reader(io.StringIO(body), delimiter=_delimiter(first)))
    h = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if h is None:
        fail(f"{path.name} is empty.")
    header = [key(c) for c in rows[h]]
    cols = {k: find_col(header, names) for k, names in (("date", DATE_COLS), ("amount", AMOUNT_COLS),
                                                        ("rate", RATE_COLS), ("tax", TAX_COLS), ("ntn", NTN_COLS),
                                                        ("reg", REG_COLS))}
    for need, label in (("date", "Date"), ("amount", "Amount")):
        if cols[need] is None:
            fail(f"{path.name} has no {label} column. The first row should name the columns, e.g. "
                 "Date, Invoice no, Customer, Amount, Tax rate, Buyer NTN.")
    if further and cols["ntn"] is None and cols["reg"] is None:
        fail("Further tax needs a column saying who is registered: Buyer NTN (or STRN), or Registered (yes/no). "
             "Set further tax to 0 or add that column.")
    body_rows = [(i + 1, r) for i, r in enumerate(rows) if i > h and any(c.strip() for c in r)]
    if len(body_rows) > MAX_ROWS:
        fail(f"{path.name} has more than {MAX_ROWS:,} sales, which is more than this app handles.")
    dates = [(n, {"Date": r[cols["date"]] if cols["date"] < len(r) else ""}) for n, r in body_rows]
    mf = month_first_file(dates, "Date")
    out, mismatched, skipped = [], 0, 0

    def at_row(n, fn, *args, **kw):   # a problem names the row of the sales file, to fix it in Excel
        try:
            return fn(*args, **kw)
        except InputError as e:
            fail(f"Row {n} of {path.name}: {e}")
    for n, r in body_rows:
        def cell(k):
            j = cols[k]
            return r[j] if j is not None and j < len(r) else ""
        d = at_row(n, parse_date, cell("date"), "Date", month_first=mf)
        if not in_range(d, start, end):
            skipped += 1
            continue
        amount = at_row(n, signed_money, cell("amount"), "Amount")
        rate = at_row(n, percent, cell("rate"), "Tax rate", default=default_rate)
        if clean(cell("tax")):
            tax = at_row(n, signed_money, cell("tax"), "Tax")
            if (tax < 0) != (amount < 0) and tax and amount:
                fail(f"Row {n} of {path.name}: the tax and the amount have different signs.")
            value = amount - tax if mode == INCLUSIVE else amount
            expected = round_paisa(Fraction(value) * rate / 100)
            if abs(expected - tax) > 100:
                mismatched += 1
        elif mode == INCLUSIVE:
            value = round_paisa(Fraction(amount) * 100 / (100 + rate))
            tax = amount - value
        else:
            value = amount
            tax = round_paisa(Fraction(amount) * rate / 100)
        registered = None
        if cols["reg"] is not None:
            rk = key(cell("reg"))
            if rk not in YES | NO:
                fail(f"Row {n} of {path.name}: Registered should be yes or no, not \"{clean(cell('reg'))}\".")
            registered = rk in YES
        elif cols["ntn"] is not None:
            registered = bool(re.sub(r"[\s\-]", "", cell("ntn")))
        ft = round_paisa(Fraction(value) * further / 100) if further and registered is False and rate else 0
        out.append({"row": n, "date": d, "value": value, "tax": tax, "further": ft, "rate": rate,
                    "registered": registered, "amount": value + tax})
    return {"sales": out, "mismatched": mismatched, "skipped": skipped, "has_tax_col": cols["tax"] is not None,
            "has_rate_col": cols["rate"] is not None, "path": path}


def group_key(s: dict, by: str):
    if by == GROUPS[0]:
        return (s["date"].year, s["date"].month), f"{MONTHS[s['date'].month - 1].title()} {s['date'].year}"
    if by == GROUPS[1]:
        return s["rate"], show_rate(s["rate"]) if s["rate"] else "0% / exempt"
    label = {True: "Registered buyers", False: "Unregistered buyers", None: "Not known"}[s["registered"]]
    return {True: 0, False: 1, None: 2}[s["registered"]], label


def run(v: dict) -> Result:
    path = sales_path(v.get("file"))
    mode = clean(v.get("mode")) or INCLUSIVE
    if mode not in MODES:
        fail("Choose whether the amounts include sales tax.")
    by = clean(v.get("group")) or GROUPS[0]
    if by not in GROUPS:
        fail("Choose how to group the report.")
    default_rate = percent(v.get("rate"), "Sales tax rate (%)")
    further = percent(v.get("further"), "Further tax (%)", default=Fraction(0))
    input_tax = money(v.get("input_tax"), "Input tax paid on purchases", allow_zero=True, required=False)
    start, end = date_range(v.get("start"), v.get("end"))
    data = read_sales(path, mode, default_rate, further, start, end)
    sales = data["sales"]
    if not sales:
        fail(f"No sales in {path.name}" + (" between those dates." if start or end else "."))
    groups: dict = {}
    for s in sales:
        k, label = group_key(s, by)
        g = groups.setdefault(k, {"label": label, "n": 0, "returns": 0, "value": 0, "tax": 0, "further": 0})
        g["n"] += 1
        g["returns"] += s["value"] < 0 or s["tax"] < 0
        for f in ("value", "tax", "further"):
            g[f] += s[f]
    tot = {f: sum(s[f] for s in sales) for f in ("value", "tax", "further")}
    output = tot["tax"] + tot["further"]
    net = output - input_tax
    rows = [[g["label"], g["n"], g["returns"], rs(g["value"]), rs(g["tax"]), rs(g["further"]),
             rs(g["value"] + g["tax"] + g["further"])] for _, g in sorted(groups.items(), key=lambda t: t[0])]
    rows.append(["Total", len(sales), sum(g["returns"] for g in groups.values()), rs(tot["value"]), rs(tot["tax"]),
                 rs(tot["further"]), rs(tot["value"] + tot["tax"] + tot["further"])])
    first, last = min(s["date"] for s in sales), max(s["date"] for s in sales)
    items = [("Sales tax payable" if net >= 0 else "Excess input tax to carry forward", rs(abs(net))),
             ("Period", f"{show_date(first)} to {show_date(last)} ({len(sales)} sale{'s' if len(sales) != 1 else ''})"),
             ("Sales before tax", rs(tot["value"])), ("Output tax", rs(tot["tax"]))]
    if further:
        items.append((f"Further tax ({show_rate(further)} on unregistered buyers)", rs(tot["further"])))
    items += [("Input tax on purchases", rs(input_tax)), ("Sales including tax", rs(tot["value"] + tot["tax"] + tot["further"]))]
    notes = []
    if data["has_tax_col"]:
        notes.append("Tax was taken from the file's own tax column.")
        if data["mismatched"]:
            notes.append(f"{data['mismatched']} row(s) have a tax more than Re 1 away from their rate: check them.")
    if not data["has_rate_col"]:
        notes.append(f"Every sale is taxed at {show_rate(default_rate)} (the file has no tax rate column).")
    if data["skipped"]:
        notes.append(f"{data['skipped']} sale(s) outside the dates were left out.")
    notes.append("Rates are as typed (example defaults): check the current ones. This is a working summary, not a filed return.")
    return Result(items=items, columns=[by, "Sales", "Returns", "Value before tax", "Sales tax", "Further tax",
                                        "Total with tax"], rows=rows, note=" ".join(notes))
