"""Sales Register core: every sale of the day in one book, with day, item and payment totals.

The book is a CSV file (Sale no, Date, Item, Qty, Rate, Discount, Amount, Payment, Note) that the app
adds rows to and that can also be opened in Excel. Amount = Qty x Rate (rounded to the paisa) - Discount.
When the book is read back every Amount is checked against Qty, Rate and Discount, so a row edited in
Excel can never give a silently wrong total. Amounts are kept in whole paisa.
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

COLUMNS = ["Sale no", "Date", "Item", "Qty", "Rate", "Discount", "Amount", "Payment", "Note"]
PAYMENTS = ["Cash", "Card", "Bank transfer", "JazzCash / Easypaisa", "Credit (udhaar)"]
GROUPS = ["Day", "Item", "Payment method", "Month"]
SHOW, ADD = "Show report", "Add this sale"
MAX_QTY = 1_000_000


def quantity(value, label: str = "Qty") -> Fraction:
    """Up to 3 decimals (e.g. 1.25 kg)."""
    s = clean(value)
    number(s, label, minimum=0, maximum=MAX_QTY, positive=True)
    d = Decimal(s.replace(",", ""))
    if d != d.quantize(Decimal("0.001")):
        fail(f"{label} can have at most 3 decimals.")
    return Fraction(d)


def show_qty(q: Fraction) -> str:
    d = Decimal(q.numerator) / Decimal(q.denominator)
    return f"{d.quantize(Decimal('0.001')).normalize():f}"


def payment(value) -> str:
    k = key(value)
    for p in PAYMENTS:
        if k == key(p) or k in [key(x) for x in p.replace("(", "/").replace(")", "").split("/")]:
            return p
    fail(f"Payment \"{clean(value)}\" should be one of: {', '.join(PAYMENTS)}.")


def amount_of(qty: Fraction, rate: int, discount: int) -> int:
    gross = qty * rate
    whole = int(gross)  # paisa, rounded half up
    if gross - whole >= Fraction(1, 2):
        whole += 1
    if discount > whole:
        fail(f"The discount ({rs(discount)}) is more than the sale itself ({rs(whole)}).")
    return whole - discount


def load(path: Path) -> list[dict]:
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    out = []
    for n, e in rows:
        qty = at_row(n, quantity, e["Qty"])
        rate = at_row(n, money, e["Rate"], "Rate")
        disc = at_row(n, money, e["Discount"] or "0", "Discount", allow_zero=True)
        amount = at_row(n, amount_of, qty, rate, disc)
        if clean(e["Amount"]) and at_row(n, money, e["Amount"], "Amount", allow_zero=True) != amount:
            fail(f"Row {n} of the book: Amount {e['Amount']} does not match Qty x Rate - Discount "
                 f"= {show_qty(qty)} x {plain(rate)} - {plain(disc)} = {plain(amount)}. Correct it in Excel.")
        no = e["Sale no"]
        if no and not re.fullmatch(r"\d{1,9}", no):
            fail(f"Row {n} of the book: Sale no \"{no}\" should be a whole number.")
        out.append({"row": n, "no": int(no) if no else 0,
                    "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf),
                    "item": at_row(n, text, e["Item"], "Item"), "qty": qty, "rate": rate, "discount": disc,
                    "amount": amount, "payment": at_row(n, payment, e["Payment"] or "Cash"), "note": e["Note"]})
    out.sort(key=lambda x: (x["date"], x["row"]))
    return out


def new_sale(v: dict, today: date, next_no: int) -> dict:
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    item = text(v.get("item"), "Item")
    qty = quantity(v.get("qty") if clean(v.get("qty")) else "1")
    rate = money(v.get("rate"), "Rate")
    disc = money(v.get("discount"), "Discount", allow_zero=True, required=False)
    amount = amount_of(qty, rate, disc)
    if amount == 0:
        fail("The sale comes to Rs 0 after the discount.")
    return {"Sale no": str(next_no), "Date": show_date(d), "Item": item, "Qty": show_qty(qty), "Rate": plain(rate),
            "Discount": plain(disc), "Amount": plain(amount), "Payment": payment(v.get("payment") or "Cash"),
            "Note": text(v.get("note"), "Note", required=False)}


def group_key(e: dict, by: str) -> tuple:
    if by == "Day":
        return (e["date"],), show_date(e["date"])
    if by == "Month":
        return (e["date"].year, e["date"].month), f"{MONTHS[e['date'].month - 1].title()} {e['date'].year}"
    name = e["item"] if by == "Item" else e["payment"]
    return (key(name),), name


def report(entries: list[dict], start, end, by: str) -> Result:
    if by not in GROUPS:
        fail("Choose how to group the report.")
    sel = [e for e in entries if in_range(e["date"], start, end)]
    if not sel:
        fail("There are no sales in the chosen dates.")
    total = sum(e["amount"] for e in sel)
    groups: dict[tuple, dict] = {}
    for e in sel:
        k, label = group_key(e, by)
        g = groups.setdefault(k, {"label": label, "n": 0, "qty": Fraction(0), "gross": 0, "disc": 0, "net": 0})
        g["n"] += 1
        g["qty"] += e["qty"]
        g["gross"] += e["amount"] + e["discount"]
        g["disc"] += e["discount"]
        g["net"] += e["amount"]
    order = sorted(groups) if by in ("Day", "Month") else sorted(groups, key=lambda k: (-groups[k]["net"], k))
    rows = [[g["label"], g["n"], show_qty(g["qty"]), rs(g["gross"]), rs(g["disc"]), rs(g["net"]),
             f"{Decimal(g['net'] * 100) / Decimal(total):.1f}%" if total else "0.0%"] for g in (groups[k] for k in order)]
    days: dict[date, int] = {}
    for e in sel:
        days[e["date"]] = days.get(e["date"], 0) + e["amount"]
    best = max(days, key=lambda d: (days[d], d))
    avg = (Decimal(total) / len(days)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    cash = sum(e["amount"] for e in sel if e["payment"] == "Cash")
    credit = sum(e["amount"] for e in sel if e["payment"] == "Credit (udhaar)")
    span = f"{show_date(min(days))} to {show_date(max(days))}"
    return Result(items=[("Total sales", rs(total)), ("Number of sales", str(len(sel))),
                         ("Days with sales", f"{len(days)} ({span})"), ("Average per day with sales", rs(int(avg))),
                         ("Best day", f"{show_date(best)}: {rs(days[best])}"), ("Cash sales", rs(cash)),
                         ("Sold on credit (udhaar)", rs(credit))],
                  columns=[by, "Sales", "Qty", "Before discount", "Discount", "Net sales", "Share"], rows=rows)


def run(v: dict, today: date) -> Result:
    action = v.get("action") or SHOW
    if action not in (SHOW, ADD):
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action == SHOW)
    start, end = date_range(v.get("start"), v.get("end"))
    added = ""
    if action == ADD:
        entries = load(path)
        row = new_sale(v, today, max([e["no"] for e in entries], default=0) + 1)
        n = add_checked(path, COLUMNS, row, load, refuse_duplicate=False)
        added = (f"Added sale no. {row['Sale no']} to row {n}: {row['Item']}, {row['Qty']} x {rs(money(row['Rate'], 'Rate'))}"
                 f" = {rs(money(row['Amount'], 'Amount', allow_zero=True))} ({row['Payment']}). ")
    entries = load(path)
    if not entries:
        fail(f"The book {path.name} has no sales yet.")
    res = report(entries, start, end, v.get("group") or "Day")
    res.note = added + "Qty adds up every item sold, so it means most when grouped by item."
    return res
