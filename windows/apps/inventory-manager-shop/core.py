"""Inventory Manager (shop) core: what is in stock, what has sold, and what to order again.

The stock book is a CSV file (Date, Item, Entry, Qty, Rate, Note) that the app adds rows to and that can
also be opened in Excel. Entries:
  Stock in        goods bought; Rate = cost per unit. Stock value uses the moving weighted average cost.
  Sale            goods sold; Rate = sale price per unit. Selling more than is in stock is refused.
  Damaged / used  goods that left without a sale; they leave at the average cost.
  Stock count     the quantity counted on the shelf; the book is set to it and the difference is shown
                  as a shortage (or excess) at the average cost.
  Reorder level   the quantity at or below which the item should be ordered again.
Entries are taken in date order (rows of one day in file order). Quantities may have 3 decimals
(1.5 kg) and are kept as whole thousandths; money is kept in exact fractions of a paisa and only
rounded for display, so totals never drift. Days of stock left = stock now / (quantity sold in the last
30 days / 30).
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

COLUMNS = ["Date", "Item", "Entry", "Qty", "Rate", "Note"]
STOCK_IN, SALE, DAMAGED, COUNT, REORDER = "Stock in (purchase)", "Sale", "Damaged / used", "Stock count", "Reorder level"
KINDS = [SALE, STOCK_IN, DAMAGED, COUNT, REORDER]
_WORDS = {STOCK_IN: {"stock in (purchase)", "stock in", "purchase", "bought", "in", "opening stock", "opening"},
          SALE: {"sale", "sold", "sell"},
          DAMAGED: {"damaged / used", "damaged", "used", "lost", "expired", "write off", "stock out"},
          COUNT: {"stock count", "count", "counted", "physical count"},
          REORDER: {"reorder level", "reorder", "minimum", "min stock"}}
LIST, LOW, ITEM, ADD = "Stock list", "Low stock (to order)", "One item's movements", "Add this entry"
ACTIONS = [LIST, LOW, ITEM, ADD]
MAX_QTY = 10_000_000      # units in one entry
MAX_RATE = 100_000_000    # rupees per unit
RECENT_DAYS = 30


def entry_kind(value) -> str:
    k = key(value)
    for kind, ws in _WORDS.items():
        if k in ws:
            return kind
    fail(f"Entry \"{clean(value)}\" should be one of: {', '.join(KINDS)}.")


def quantity(value, label: str = "Qty", *, allow_zero: bool = False) -> int:
    """'1.5' -> 1500 (thousandths of a unit)."""
    s = clean(value)
    if not s:
        fail(f"Enter the {label.lower()}.")
    n = number(s, label, minimum=0, maximum=MAX_QTY)
    if n == 0 and not allow_zero:
        fail(f"{label} must be greater than 0.")
    d = Decimal(s.replace(",", ""))
    if d != d.quantize(Decimal("0.001")):
        fail(f"{label} can have at most 3 decimals.")
    return int(d * 1000)


def show_qty(q: int) -> str:
    sign = "-" if q < 0 else ""
    w, f = divmod(abs(q), 1000)
    return sign + (f"{w:,}" if not f else f"{w:,}.{f:03d}".rstrip("0"))


def plain_qty(q: int) -> str:
    return show_qty(q).replace(",", "")


def paisa(x: Fraction) -> int:
    """Round an exact paisa amount half up (away from zero) to a whole paisa."""
    n = abs(x)
    r = n.numerator // n.denominator
    r += n - r >= Fraction(1, 2)
    return r if x >= 0 else -r


def rate(kind: str, value) -> int:
    if kind not in (STOCK_IN, SALE):
        return 0
    p = money(value, "Sale price per unit" if kind == SALE else "Cost per unit", allow_zero=kind == STOCK_IN)
    if p > MAX_RATE * 100:
        fail(f"Rate must be at most Rs {MAX_RATE:,} per unit.")
    return p


def load(path: Path) -> list[dict]:
    """Every row, checked, in date order, then replayed (so a sale of stock that was not there names its row)."""
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    out = []
    for n, e in rows:
        kind = at_row(n, entry_kind, e["Entry"])
        out.append({"row": n, "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf),
                    "item": at_row(n, text, e["Item"], "Item"), "kind": kind,
                    "qty": at_row(n, quantity, e["Qty"], allow_zero=kind in (COUNT, REORDER)),
                    "rate": at_row(n, rate, kind, e["Rate"]), "note": e["Note"]})
    out.sort(key=lambda x: (x["date"], x["row"]))
    replay(out)
    return out


def replay(entries: list[dict], start: date | None = None, end: date | None = None, today: date | None = None
           ) -> dict[str, dict]:
    """{item key: state} after every entry up to `end`. Sales from `start` to `end` are totalled, and the
    quantity sold in the 30 days up to `today` gives the days of stock left."""
    items: dict[str, dict] = {}
    for e in entries:
        if end and e["date"] > end:
            break
        k = key(e["item"])
        s = items.setdefault(k, {"name": e["item"], "qty": 0, "value": Fraction(0), "level": None, "sold": 0,
                                 "sales": 0, "cost": Fraction(0), "lost": Fraction(0), "lost_qty": 0, "recent": 0,
                                 "last_cost": None, "price": None, "moves": []})
        q = e["qty"]
        # paisa per thousandth of a unit; goods found with none in the book are valued at the last cost
        avg = s["value"] / s["qty"] if s["qty"] else Fraction(s["last_cost"] or 0, 1000)
        change, cost = 0, Fraction(0)
        if e["kind"] == STOCK_IN:
            change = q
            s["value"] += Fraction(q * e["rate"], 1000)
            s["last_cost"] = e["rate"]
        elif e["kind"] in (SALE, DAMAGED):
            if q > s["qty"]:
                fail(f"Row {e['row']} of the book: {show_qty(q)} {e['item']} "
                     f"{'sold' if e['kind'] == SALE else 'written off'} on {show_date(e['date'])}, but only "
                     f"{show_qty(s['qty'])} in stock then.")
            change, cost = -q, avg * q
            s["value"] -= cost
            if e["kind"] == SALE:
                s["price"] = e["rate"]
                amount = paisa(Fraction(q * e["rate"], 1000))
                if in_range(e["date"], start, end):
                    s["sold"] += q
                    s["sales"] += amount
                    s["cost"] += cost
                if today and 0 <= (today - e["date"]).days < RECENT_DAYS:
                    s["recent"] += q
            elif in_range(e["date"], start, end):
                s["lost"] += cost
                s["lost_qty"] += q
        elif e["kind"] == COUNT:
            change = q - s["qty"]
            cost = -avg * change
            s["value"] += avg * change
            if change < 0 and in_range(e["date"], start, end):
                s["lost"] += cost
                s["lost_qty"] += -change
        else:
            s["level"] = q
        s["qty"] += change
        if not s["qty"]:
            s["value"] = Fraction(0)
        s["moves"].append((e, change, cost, s["qty"], s["value"]))
    return items


def avg_cost(s: dict) -> Fraction | None:
    """Average cost of one unit in paisa (None when there is no stock)."""
    return s["value"] * 1000 / s["qty"] if s["qty"] else None


def status(s: dict) -> str:
    if s["qty"] <= 0:
        return "Out of stock"
    if s["level"] is not None and s["qty"] <= s["level"]:
        return "Low"
    return "OK"


def days_left(s: dict) -> str:
    if s["qty"] <= 0:
        return "0"
    if not s["recent"]:
        return "no sales in 30 days"
    return f"{s['qty'] * RECENT_DAYS // s['recent']:,}"


def period_text(start, end) -> str:
    return " ".join(x for x in (("from " + show_date(start)) if start else "", ("to " + show_date(end)) if end else "") if x)


def stock_list(entries: list[dict], start, end, today: date, low_only: bool) -> Result:
    items = replay(entries, start, end, today)
    shown = [s for s in items.values() if not low_only or status(s) != "OK"]
    order = {"Out of stock": 0, "Low": 1, "OK": 2}
    shown.sort(key=lambda s: (order[status(s)], key(s["name"])))
    value = sum((s["value"] for s in items.values()), Fraction(0))
    sales = sum(s["sales"] for s in items.values())
    cost = sum((s["cost"] for s in items.values()), Fraction(0))
    profit = sales - cost
    low = sum(status(s) != "OK" for s in items.values())
    period = period_text(start, end)
    if low_only:
        rows = [[s["name"], show_qty(s["qty"]), show_qty(s["level"]) if s["level"] is not None else "not set",
                 status(s), show_qty(max(s["level"] - s["qty"], 0)) if s["level"] is not None else "",
                 rs(s["last_cost"]) if s["last_cost"] is not None else "", days_left(s)] for s in shown]
        return Result(items=[("Items to order", str(len(shown))), ("Out of stock", str(sum(s["qty"] <= 0 for s in shown))),
                             ("Items in the book", str(len(items)))],
                      columns=["Item", "In stock", "Reorder level", "Status", "Short of the level by", "Last cost",
                               "Days of stock left"], rows=rows,
                      note="Items at or below their reorder level, and items with none left. Set a level with the "
                           "entry Reorder level. Days left use the last 30 days of sales.")
    rows = []
    for s in shown:
        a = avg_cost(s)
        rows.append([s["name"], show_qty(s["qty"]), status(s), rs(paisa(a)) if a is not None else "",
                     rs(paisa(s["value"])), rs(s["price"]) if s["price"] is not None else "", show_qty(s["sold"]),
                     rs(s["sales"]), days_left(s)])
    share = (Decimal(profit.numerator) / Decimal(profit.denominator) * 100 / Decimal(sales)).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP) if sales else None
    margin = f" ({share}% of sales)" if sales else ""
    lost = sum((s["lost"] for s in items.values()), Fraction(0))
    return Result(items=[("Items", str(len(items))), ("Low or out of stock", str(low)),
                         ("Stock value" + (f" on {show_date(end)}" if end else " now"), rs(paisa(value))),
                         ("Sales" + (f" ({period})" if period else ""), rs(sales)),
                         ("Gross profit", rs(paisa(profit)) + margin),
                         ("Short at counts, damaged or used", rs(paisa(lost)))],
                  columns=["Item", "In stock", "Status", "Average cost", "Stock value", "Last sale price", "Qty sold",
                           "Sales", "Days of stock left"], rows=rows,
                  note="Out of stock and low items first. Stock is valued at the moving average cost; gross profit = "
                       "sales - average cost of the goods sold.")


def item_view(entries: list[dict], who: str, today: date) -> Result:
    items = replay(entries, today=today)
    k = find_name(who, {k: s["name"] for k, s in items.items()}, "item")
    s = items[k]
    rows = []
    for e, change, cost, after, value in s["moves"]:
        what = e["kind"]
        if e["kind"] == COUNT:
            what = f"Stock count ({'short ' + show_qty(-change) if change < 0 else 'excess ' + show_qty(change) if change > 0 else 'matched'})"
        rows.append([show_date(e["date"]), what, show_qty(change) if e["kind"] != REORDER else show_qty(e["qty"]),
                     rs(e["rate"]) if e["kind"] in (STOCK_IN, SALE) else "", show_qty(after),
                     rs(paisa(value * 1000 / after)) if after else "", e["note"]])
    a = avg_cost(s)
    return Result(items=[(s["name"], f"{show_qty(s['qty'])} in stock ({status(s)})"),
                         ("Average cost", rs(paisa(a)) if a is not None else "no stock"),
                         ("Stock value", rs(paisa(s["value"]))),
                         ("Reorder level", show_qty(s["level"]) if s["level"] is not None else "not set"),
                         ("Sold in the last 30 days", show_qty(s["recent"])), ("Days of stock left", days_left(s))],
                  columns=["Date", "Entry", "Qty in/out", "Rate", "Stock after", "Average cost after", "Note"],
                  rows=rows, note="For a Reorder level row, Qty in/out shows the level set.")


def add(path: Path, entries: list[dict], v: dict, today: date) -> str:
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    kind = entry_kind(v.get("kind"))
    name = text(v.get("item"), "Item")
    items = replay(entries)
    k = key(name)
    if k in items:
        name = items[k]["name"]  # keep the spelling already in the book
    elif kind not in (STOCK_IN, REORDER):
        if not items:
            fail(f"{name} is not in the book yet. Start with a Stock in entry.")
        find_name(name, {k: s["name"] for k, s in items.items()}, "item")
    elif items:
        close = difflib.get_close_matches(k, list(items), n=1, cutoff=0.85)
        if close and clean(v.get("note")).casefold() != "new item":
            fail(f"{name} is a new item, but {items[close[0]]['name']} is already in the book. Use that name, "
                 "or write \"new item\" in the note to add it anyway.")
    q = quantity(v.get("qty"), "Counted qty" if kind == COUNT else "Reorder level" if kind == REORDER else "Qty",
                 allow_zero=kind in (COUNT, REORDER))
    r = rate(kind, v.get("rate"))
    row = {"Date": show_date(d), "Item": name, "Entry": kind, "Qty": plain_qty(q),
           "Rate": plain(r) if kind in (STOCK_IN, SALE) else "", "Note": text(v.get("note"), "Note", required=False)}
    n = add_checked(path, COLUMNS, row, load)
    s = replay(load(path))[k]
    msg = f"Row {n}: {kind} of {show_qty(q)} {name}" if kind != REORDER else f"Row {n}: reorder level of {name} set to {show_qty(q)}"
    if kind == SALE:
        msg += f" at {rs(r)} = {rs(paisa(Fraction(q * r, 1000)))}"
        a = s["moves"][-1][2] / q * 1000 if q else Fraction(0)
        if r < a:
            msg += f" (below the average cost of {rs(paisa(a))})"
    elif kind == COUNT:
        change = s["moves"][-1][1]
        msg += f": {'short ' + show_qty(-change) if change < 0 else 'excess ' + show_qty(change) if change > 0 else 'matches the book'}"
    msg += f". Now {show_qty(s['qty'])} in stock"
    if status(s) == "Low":
        msg += f", at or below the reorder level of {show_qty(s['level'])}: order more"
    return msg + "."


def run(v: dict, today: date) -> Result:
    action = v.get("action") or LIST
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != ADD)
    entries = load(path)
    if action == ADD:
        msg = add(path, entries, v, today)
        res = item_view(load(path), clean(v.get("item")), today)
        res.items.insert(0, ("Done", msg))
        return res
    if not entries:
        fail(f"The book {path.name} has no entries yet.")
    if action == ITEM:
        who = clean(v.get("item"))
        if not who:
            fail("Type the item to see its movements.")
        return item_view(entries, who, today)
    start, end = date_range(v.get("start"), v.get("end"))
    if end and end > today:
        fail(f"The To date {show_date(end)} is in the future.")
    res = stock_list(entries, start, end, today if not end else end, action == LOW)
    res.note += f" The book is {path}; it can also be opened in Excel."
    return res
