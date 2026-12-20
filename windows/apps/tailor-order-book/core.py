"""Tailor Order Book core: each customer's measurements, the price, advance and delivery date of every
order, and which suits are due when.

The book is a CSV file that the app adds rows to and that can also be opened in Excel. A "New order"
row holds the customer, garment, measurements (in inches), price, advance and delivery date; later
"Update" rows with the same order no change the status, add a payment or move the delivery date.
A returning customer's last measurements for the same garment are used when none are typed, and can
be looked up by name or phone. Balance = price - payments. An order is open until it is Delivered or
Cancelled; an open order past its delivery date is late. Amounts are kept in whole paisa.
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

COLUMNS = ["Date", "Order no", "Entry", "Customer", "Phone", "Garment", "Measurements", "Price", "Paid",
           "Delivery date", "Status", "Note"]
NEW, UPDATE = "New order", "Update"
STATUSES = ["Received", "Cutting", "Stitching", "Ready", "Delivered", "Cancelled"]
CLOSED = ("Delivered", "Cancelled")
KEEP = "(no change)"
STATUS_CHOICES = [KEEP] + STATUSES
SHOW, ADD, CHANGE, FIND = "Show orders", "Add new order", "Update an order", "Find a customer's measurements"
VIEWS = ["Open orders", "Late orders", "Deliveries per day", "All orders"]
GLYPHS = {"½": Fraction(1, 2), "¼": Fraction(1, 4), "¾": Fraction(3, 4), "⅛": Fraction(1, 8), "⅜": Fraction(3, 8),
          "⅝": Fraction(5, 8), "⅞": Fraction(7, 8)}
MAX_INCHES = 120


def phone(value) -> str:
    """Pakistani mobiles are kept as 0300-1234567 so Excel cannot drop the leading 0."""
    t = clean(value)
    if not t:
        return ""
    digits = re.sub(r"[\s\-().]", "", t)
    if not re.fullmatch(r"\+?\d{7,15}", digits):
        fail(f"Phone \"{t}\" is not a phone number (7 to 15 digits).")
    if re.fullmatch(r"3\d{9}", digits):  # Excel turned 03001234567 into 3001234567
        digits = "0" + digits
    if re.fullmatch(r"03\d{9}", digits):
        return f"{digits[:4]}-{digits[4:]}"
    return t


def phone_key(value) -> str:
    d = re.sub(r"\D", "", value or "")
    return d[-10:] if len(d) >= 10 else d  # 0300-1234567 and +92 300 1234567 are the same number


def inches(value: str, name: str) -> Fraction:
    """'40', '19.5', '18 1/2', '23½', '15¾' -> inches as an exact fraction."""
    t = clean(value).replace('"', "").strip()
    t = re.sub(r"(?i)\s*(inches|inch|in)$", "", t)
    m = re.fullmatch(r"(\d{1,3})?\s*([½¼¾⅛⅜⅝⅞])", t)
    if m:
        v = int(m[1] or 0) + GLYPHS[m[2]]
    else:
        m = re.fullmatch(r"(?:(\d{1,3})\s+)?(\d{1,2})/(\d{1,2})", t)
        if m:
            if int(m[3]) == 0 or int(m[2]) >= int(m[3]):
                fail(f"{name}: \"{value}\" is not a measurement.")
            v = int(m[1] or 0) + Fraction(int(m[2]), int(m[3]))
        elif re.fullmatch(r"\d{1,3}(\.\d{1,3})?", t):
            v = Fraction(Decimal(t))
        else:
            fail(f"{name}: \"{value}\" is not a measurement. Use inches like 40, 19.5 or 18 1/2.")
    if not 0 < v <= MAX_INCHES:
        fail(f"{name} must be more than 0 and at most {MAX_INCHES} inches.")
    return v


def parse_measurements(value) -> list[tuple[str, Fraction]]:
    """'Length 40, Chest 21, Shoulder 18 1/2' -> [(name, inches)]. Names must not repeat."""
    out: list[tuple[str, Fraction]] = []
    for part in [p.strip() for p in re.split(r"[,;\n]+", str(value or "")) if p.strip()]:
        m = re.fullmatch(r"(.*?[^\d\s:=])\s*[:=]?\s*(\d[\d\s./]*[½¼¾⅛⅜⅝⅞]?|[½¼¾⅛⅜⅝⅞])\s*(?:\"|in|inch|inches)?", part)
        if not m:
            fail(f"\"{part}\" should be a name and a measurement, e.g. Chest 21.")
        name = text(m[1], "Measurement name", max_len=25)
        if any(key(name) == key(n) for n, _ in out):
            fail(f"{name} is given twice in the measurements.")
        out.append((name, inches(m[2], name)))
    if len(out) > 30:
        fail("Enter at most 30 measurements.")
    return out


def show_inches(v: Fraction) -> str:
    whole, part = divmod(v, 1)
    for g, f in GLYPHS.items():
        if part == f:
            return f"{whole}{g}" if whole else g
    if part == 0:
        return str(whole)
    return f"{Decimal(v.numerator) / Decimal(v.denominator):.2f}".rstrip("0").rstrip(".")


def store(ms: list[tuple[str, Fraction]]) -> str:
    """Written into the book with decimals, which any program can read: 'Length 40, Waist 19.5'."""
    def dec(v):
        return f"{(Decimal(v.numerator) / Decimal(v.denominator)).quantize(Decimal('0.001')).normalize():f}"
    return ", ".join(f"{n} {dec(v)}" for n, v in ms)


def display(ms: list[tuple[str, Fraction]]) -> str:
    return ", ".join(f"{n} {show_inches(v)}" for n, v in ms)


def status_of(value) -> str:
    k = key(value)
    for s in STATUSES:
        if k == key(s):
            return s
    fail(f"Status \"{clean(value)}\" should be one of: {', '.join(STATUSES)}.")


def order_no(value) -> str:
    t = clean(value)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9\-/]{0,19}", t):
        fail(f"Order no \"{t}\" should be letters and numbers, e.g. 15 or A-15.")
    return t


def chosen_status(v: dict) -> str:
    s = clean(v.get("status"))
    return "" if s == KEEP else s


def load(path: Path) -> dict[str, dict]:
    rows = read_book(path, COLUMNS)
    mf = month_first_file([(n, {"d": e[c]}) for n, e in rows for c in ("Date", "Delivery date")], "d")
    events = sorted(((at_row(n, parse_date, e["Date"], "Date", month_first=mf), n, e) for n, e in rows),
                    key=lambda t: (t[0], t[1]))
    orders: dict[str, dict] = {}
    for d, n, e in events:
        no = at_row(n, order_no, e["Order no"])
        k = key(no)
        due = at_row(n, parse_date, e["Delivery date"], "Delivery date", month_first=mf) if e["Delivery date"] else None
        price = at_row(n, money, e["Price"], "Price") if e["Price"] else None
        paid = at_row(n, money, e["Paid"], "Paid", allow_zero=True, required=False)
        status = at_row(n, status_of, e["Status"]) if e["Status"] else None
        if key(e["Entry"]) == key(NEW):
            if k in orders:
                fail(f"Row {n} of the book: order {no} was already opened in row {orders[k]['row']}.")
            if price is None or due is None:
                fail(f"Row {n} of the book: a new order needs a Price and a Delivery date.")
            orders[k] = {"row": n, "no": no, "date": d, "customer": at_row(n, text, e["Customer"], "Customer"),
                         "phone": at_row(n, phone, e["Phone"]), "garment": e["Garment"] or "Suit",
                         "measures": at_row(n, parse_measurements, e["Measurements"]), "price": price, "paid": 0,
                         "due": due, "status": status or "Received", "last": d}
        elif key(e["Entry"]) == key(UPDATE):
            if k not in orders:
                fail(f"Row {n} of the book: update for order {no}, which has no New order row before it.")
            o = orders[k]
            o["price"] = price if price is not None else o["price"]
            o["due"] = due or o["due"]
            o["status"] = status or o["status"]
            o["last"] = d
        else:
            fail(f"Row {n} of the book: Entry should be \"{NEW}\" or \"{UPDATE}\".")
        o = orders[k]
        o["paid"] += paid
        if o["paid"] > o["price"]:
            fail(f"Row {n} of the book: order {no} has been paid {rs(o['paid'])}, more than its price {rs(o['price'])}.")
    return orders


def same_customer(o: dict, name: str, ph: str) -> bool:
    if ph and o["phone"]:
        return phone_key(o["phone"]) == phone_key(ph)
    return key(o["customer"]) == key(name)


def last_measurements(orders: dict, name: str, ph: str, garment: str):
    found = [o for o in orders.values() if same_customer(o, name, ph) and key(o["garment"]) == key(garment)
             and o["measures"]]
    return max(found, key=lambda o: (o["date"], o["row"])) if found else None


def new_order(v: dict, today: date, orders: dict) -> tuple[dict, str]:
    d = optional_date(v.get("date"), "Order date", today)
    if d > today:
        fail(f"The order date {show_date(d)} is in the future.")
    if clean(v.get("order")):
        no = order_no(v.get("order"))
    else:
        no = str(max([int(o["no"]) for o in orders.values() if o["no"].isdigit()], default=0) + 1)
    if key(no) in orders:
        fail(f"Order {no} already exists. Choose Update an order to change it.")
    name = text(v.get("customer"), "Customer")
    ph = phone(v.get("phone"))
    garment = text(v.get("garment") or "Shalwar kameez", "Garment", max_len=40)
    ms = parse_measurements(v.get("measurements"))
    reused = ""
    if not ms:
        old = last_measurements(orders, name, ph, garment)
        if not old:
            fail(f"Enter the measurements: there are none from before for {name} ({garment}).")
        ms = old["measures"]
        reused = f"Measurements copied from order {old['no']} of {show_date(old['date'])}. "
    price = money(v.get("price"), "Price")
    paid = money(v.get("paid"), "Advance", allow_zero=True, required=False)
    if paid > price:
        fail(f"The advance ({rs(paid)}) is more than the price ({rs(price)}).")
    due = parse_date(v.get("due"), "Delivery date")
    if due < d:
        fail("The delivery date is before the order date.")
    row = {"Date": show_date(d), "Order no": no, "Entry": NEW, "Customer": name, "Phone": ph, "Garment": garment,
           "Measurements": store(ms), "Price": plain(price), "Paid": plain(paid) if paid else "",
           "Delivery date": show_date(due), "Status": status_of(chosen_status(v) or "Received"),
           "Note": text(v.get("note"), "Note", required=False, max_len=200)}
    return row, reused


def update(v: dict, today: date, orders: dict) -> dict:
    if not clean(v.get("order")):
        fail("Enter the order no to update.")
    no = order_no(v.get("order"))
    if key(no) not in orders:
        fail(f"There is no order {no} in this book.")
    o = orders[key(no)]
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    if d < o["last"]:
        fail(f"The date {show_date(d)} is before the last entry for order {o['no']} ({show_date(o['last'])}).")
    price = money(v.get("price"), "Price") if clean(v.get("price")) else None
    paid = money(v.get("paid"), "Payment", allow_zero=True, required=False)
    total = price if price is not None else o["price"]
    if o["paid"] + paid > total:
        fail(f"Order {o['no']} would be paid {rs(o['paid'] + paid)}, more than its price {rs(total)}.")
    due = parse_date(v.get("due"), "Delivery date") if clean(v.get("due")) else None
    if due and due < o["date"]:
        fail("The new delivery date is before the order date.")
    return {"Date": show_date(d), "Order no": o["no"], "Entry": UPDATE, "Customer": o["customer"], "Phone": "",
            "Garment": "", "Measurements": "", "Price": plain(price) if price is not None else "",
            "Paid": plain(paid) if paid else "", "Delivery date": show_date(due) if due else "",
            "Status": status_of(chosen_status(v) or o["status"]),
            "Note": text(v.get("note"), "Note", required=False, max_len=200)}


def when(o: dict, today: date) -> str:
    if o["status"] in CLOSED:
        return f"{o['status'].lower()} {show_date(o['last'])}"
    days = (o["due"] - today).days
    if days == 0:
        return "due today"
    return f"{days} day{'s' if days != 1 else ''} left" if days > 0 else f"{-days} day{'s' if days != -1 else ''} late"


def report(orders: dict, today: date, view: str) -> Result:
    if view not in VIEWS:
        fail("Choose which orders to show.")
    open_ = sorted((o for o in orders.values() if o["status"] not in CLOSED), key=lambda o: (o["due"], o["row"]))
    late = [o for o in open_ if o["due"] < today]
    soon = [o for o in open_ if 0 <= (o["due"] - today).days <= 1]
    to_collect = sum(o["price"] - o["paid"] for o in orders.values() if o["status"] != "Cancelled")
    items = [("Open orders", str(len(open_))), ("Late", str(len(late))), ("Due today or tomorrow", str(len(soon))),
             ("Balance to collect", rs(to_collect))]
    if view == "Deliveries per day":
        days: dict[date, list] = {}
        for o in open_:
            days.setdefault(o["due"], []).append(o)
        rows = [[show_date(d), "late" if d < today else "today" if d == today else "tomorrow" if (d - today).days == 1
                 else f"in {(d - today).days} days",
                 len(os_), ", ".join(f"{o['customer']} ({o['garment']})" for o in os_)] for d, os_ in sorted(days.items())]
        return Result(items=items, columns=["Delivery date", "When", "Orders", "For"], rows=rows,
                      note="Open orders only, by delivery date.")
    pick = {"Open orders": open_, "Late orders": late,
            "All orders": sorted(orders.values(), key=lambda o: (o["status"] in CLOSED, o["due"], o["row"]))}[view]
    rows = [[o["no"], o["customer"], o["phone"], o["garment"], show_date(o["due"]), when(o, today), o["status"],
             rs(o["price"]), rs(o["paid"]), rs(o["price"] - o["paid"]) if o["status"] != "Cancelled" else "-"]
            for o in pick]
    return Result(items=items, columns=["Order", "Customer", "Phone", "Garment", "Delivery", "When", "Status", "Price",
                                        "Paid", "Balance"], rows=rows)


def find(orders: dict, v: dict) -> Result:
    name, ph = clean(v.get("customer")), phone(v.get("phone"))
    if not name and not ph:
        fail("Enter the customer's name or phone to find their measurements.")
    mine = sorted((o for o in orders.values() if same_customer(o, name, ph)), key=lambda o: (o["date"], o["row"]))
    if not mine:
        names = {key(o["customer"]): o["customer"] for o in orders.values()}
        find_name(name or ph, names, "customer")
    latest: dict[str, dict] = {}
    for o in mine:
        latest[key(o["garment"])] = o
    items = [(o["garment"], display(o["measures"])) for o in latest.values()]
    rows = [[o["no"], show_date(o["date"]), o["garment"], display(o["measures"]), o["status"]] for o in reversed(mine)]
    return Result(items=[(mine[-1]["customer"], f"{len(mine)} order(s), phone {mine[-1]['phone'] or 'not given'}")]
                  + items, columns=["Order", "Date", "Garment", "Measurements (inches)", "Status"], rows=rows,
                  note="Latest measurements for each garment are shown above.")


def run(v: dict, today: date) -> Result:
    action = v.get("action") or SHOW
    if action not in (SHOW, ADD, CHANGE, FIND):
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != ADD)
    note = ""
    if action in (ADD, CHANGE):
        orders = load(path)
        if action == ADD:
            row, note = new_order(v, today, orders)
        else:
            row = update(v, today, orders)
        n = add_checked(path, COLUMNS, row, load)
        note += f"{'Added order' if action == ADD else 'Updated order'} {row['Order no']} in row {n} ({row['Status']}). "
    orders = load(path)
    if not orders:
        fail(f"The book {path.name} has no orders yet.")
    res = find(orders, v) if action == FIND else report(orders, today, v.get("view") or VIEWS[0])
    res.note = note + res.note
    return res
