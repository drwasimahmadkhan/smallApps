"""Rental Equipment Tracker core: what is rented out, to whom, when it is due back and what is owed.

The book is a CSV file (Date, Rental no, Entry, Customer, Phone, Item, Qty, Rate, Due date, Amount, Note) that
the app adds rows to and that can also be opened in Excel. Entries:
  Rent out      Qty of an item leaves at a Rate per item per day, due back on the Due date; Amount = the
                security deposit taken (optional). One rental can hold several items.
  Return        Qty of an item comes back (part of it is fine). Returns clear the oldest units first.
  Extra charge  Amount added to the rental (damage, loss, delivery).
  Payment       Amount received.
Rent = qty x rate x days, where days = return date - date out, with at least 1 day (out and back the same day
is one day). Units still out are charged up to today, so the balance grows until they come back. Balance =
rent + extra charges - deposit - payments; a negative balance is money to refund. Amounts are in whole paisa.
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

from smallapps_win.spec import Result

COLUMNS = ["Date", "Rental no", "Entry", "Customer", "Phone", "Item", "Qty", "Rate", "Due date", "Amount", "Note"]
OUT, RETURN, EXTRA, PAYMENT = "Rent out", "Return", "Extra charge", "Payment"
KINDS = [OUT, RETURN, EXTRA, PAYMENT]
DUE, STATEMENT, ALL = "Items out and due back", "One rental's bill", "All rentals"
VIEWS = [DUE, STATEMENT, ALL]
ACTIONS = VIEWS + [f"Add: {k}" for k in KINDS]
MAX_QTY = 100_000
MAX_RATE = 10_000_000


def kind(value) -> str:
    k = key(value)
    for x in KINDS:
        if k == key(x):
            return x
    fail(f"Entry \"{clean(value)}\" should be one of {', '.join(KINDS)}.")


def qty(value, label: str = "Qty") -> int:
    return int(number(clean(value), label, minimum=1, maximum=MAX_QTY, integer=True))


def rental_no(value) -> str:
    t = clean(value).upper()
    m = re.fullmatch(r"([A-Z]{0,4})-?(\d{1,7})", t)
    if not m:
        fail(f"Rental number \"{clean(value)}\" should be like R-12.")
    return f"{m[1] or 'R'}-{int(m[2])}"


def days(a: date, b: date) -> int:
    return max(1, (b - a).days)


def load(path: Path, today: date | None = None) -> dict[str, dict]:
    """{rental no: rental} with every row checked and the rent worked out (up to today for units still out)."""
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    entries = []
    for n, e in rows:
        entries.append({"row": n, "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf),
                        "no": at_row(n, rental_no, e["Rental no"]), "kind": at_row(n, kind, e["Entry"]), "e": e})
    entries.sort(key=lambda x: (x["date"], x["row"]))
    rentals: dict[str, dict] = {}
    for x in entries:
        n, e, no, k = x["row"], x["e"], x["no"], x["kind"]
        r = rentals.get(no)
        if r is None:
            if k != OUT:
                fail(f"Row {n} of the book: rental {no} has no Rent out row before it.")
            r = rentals[no] = {"no": no, "customer": "", "phone": "", "lots": [], "closed": [], "extra": 0,
                               "deposit": 0, "paid": 0, "start": x["date"], "last": x["date"], "rows": []}
        r["rows"].append(x)
        r["last"] = max(r["last"], x["date"])
        if e["Customer"]:
            cust = at_row(n, text, e["Customer"], "Customer", max_len=80)
            if r["customer"] and key(cust) != key(r["customer"]):
                fail(f"Row {n} of the book: rental {no} belongs to {r['customer']}, not {cust}.")
            r["customer"] = r["customer"] or cust
        if e["Phone"] and not r["phone"]:
            r["phone"] = e["Phone"]
        item = at_row(n, text, e["Item"], "Item", required=k in (OUT, RETURN), max_len=80)
        if k == OUT:
            q = at_row(n, qty, e["Qty"])
            rate = at_row(n, money, e["Rate"], "Rate", allow_zero=True)
            if rate > MAX_RATE * 100:
                fail(f"Row {n} of the book: the rate is more than Rs {MAX_RATE:,} a day.")
            due = at_row(n, parse_date, e["Due date"], "Due date", month_first=mf)
            if due < x["date"]:
                fail(f"Row {n} of the book: the due date {show_date(due)} is before the date out.")
            r["deposit"] += at_row(n, money, e["Amount"], "Deposit", allow_zero=True, required=False)
            r["lots"].append({"item": item, "qty": q, "rate": rate, "out": x["date"], "due": due})
        elif k == RETURN:
            q = at_row(n, qty, e["Qty"])
            have = sum(l["qty"] for l in r["lots"] if key(l["item"]) == key(item))
            if q > have:
                fail(f"Row {n} of the book: {q} {item} returned, but only {have} of rental {no} are out.")
            for l in r["lots"]:
                if q and key(l["item"]) == key(item):
                    take = min(q, l["qty"])
                    r["closed"].append({**l, "qty": take, "back": x["date"],
                                        "rent": take * l["rate"] * days(l["out"], x["date"])})
                    l["qty"] -= take
                    q -= take
            r["lots"] = [l for l in r["lots"] if l["qty"]]
        elif k == EXTRA:
            r["extra"] += at_row(n, money, e["Amount"], "Extra charge")
        else:
            r["paid"] += at_row(n, money, e["Amount"], "Payment")
    for r in rentals.values():
        r["rent_done"] = sum(c["rent"] for c in r["closed"])
        upto = today or r["last"]
        r["rent_open"] = sum(l["qty"] * l["rate"] * days(l["out"], max(upto, l["out"])) for l in r["lots"])
        r["balance"] = r["rent_done"] + r["rent_open"] + r["extra"] - r["deposit"] - r["paid"]
    return rentals


def balance_text(p: int) -> str:
    return f"{rs(p)} to collect" if p > 0 else f"{rs(-p)} to refund" if p < 0 else "Settled"


def new_row(v: dict, k: str, book: dict, today: date) -> dict:
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    raw_no = clean(v.get("rental"))
    row = {"Date": show_date(d), "Entry": k, "Customer": "", "Phone": "", "Item": "", "Qty": "", "Rate": "",
           "Due date": "", "Amount": "", "Note": text(v.get("note"), "Note", required=False)}
    if k == OUT and not raw_no:
        best = max((int(re.search(r"\d+$", no)[0]) for no in book), default=0)
        no = f"R-{best + 1}"
    else:
        if not raw_no:
            fail("Enter the rental number (the list of items out shows it), e.g. R-12.")
        no = rental_no(raw_no)
        if k != OUT and no not in book:
            fail(f"There is no rental {no} in this book.")
    row["Rental no"] = no
    old = book.get(no)
    if k == OUT:
        cust = text(v.get("customer"), "Customer", required=old is None, max_len=80)
        if old and cust and key(cust) != key(old["customer"]):
            fail(f"Rental {no} belongs to {old['customer']}. Leave Rental no empty to start a new rental.")
        row["Customer"] = cust or old["customer"]
        row["Phone"] = text(v.get("phone"), "Phone", required=False, max_len=30)
        row["Item"] = text(v.get("item"), "Item", max_len=80)
        row["Qty"] = str(qty(v.get("qty")))
        rate = money(v.get("rate"), "Rate (Rs per item per day)", allow_zero=True)
        if rate > MAX_RATE * 100:
            fail(f"The rate is more than Rs {MAX_RATE:,} a day.")
        row["Rate"] = plain(rate)
        due = parse_date(v.get("due"), "Due back date")
        if due < d:
            fail(f"The due date {show_date(due)} is before the date out {show_date(d)}.")
        row["Due date"] = show_date(due)
        dep = money(v.get("amount"), "Deposit", allow_zero=True, required=False)
        row["Amount"] = plain(dep) if dep else ""
    elif k == RETURN:
        item = text(v.get("item"), "Item", max_len=80)
        lots = [l for l in old["lots"] if key(l["item"]) == key(item)]
        if not lots:
            out_items = sorted({l["item"] for l in old["lots"]})
            fail(f"No {item} of rental {no} is out." + (f" Out now: {', '.join(out_items)}." if out_items else
                                                         " Everything has come back."))
        if d < min(l["out"] for l in lots):
            fail(f"The return date {show_date(d)} is before {item} went out.")
        row["Item"] = lots[0]["item"]
        q = clean(v.get("qty"))
        row["Qty"] = str(qty(q)) if q else str(sum(l["qty"] for l in lots))   # empty = all of it
    else:
        row["Item"] = text(v.get("item"), "Item", required=False, max_len=80)
        row["Amount"] = plain(money(v.get("amount"), "Amount"))
    return row


def statement(r: dict, today: date) -> Result:
    rows = []
    for c in sorted(r["closed"], key=lambda c: (c["back"], c["out"])):
        rows.append([c["item"], c["qty"], show_date(c["out"]), show_date(c["back"]), days(c["out"], c["back"]),
                     rs(c["rate"]), rs(c["rent"]), "back"])
    for l in r["lots"]:
        d = days(l["out"], max(today, l["out"]))
        late = (today - l["due"]).days
        rows.append([l["item"], l["qty"], show_date(l["out"]), "still out", d, rs(l["rate"]),
                     rs(l["qty"] * l["rate"] * d), f"{late} days late" if late > 0 else f"due {show_date(l['due'])}"])
    return Result(items=[(f"{r['no']} {r['customer']}", balance_text(r["balance"])),
                         ("Rent", rs(r["rent_done"] + r["rent_open"]) + (" (so far)" if r["lots"] else "")),
                         ("Extra charges", rs(r["extra"])), ("Deposit taken", rs(r["deposit"])),
                         ("Payments", rs(r["paid"])),
                         ("Items still out", str(sum(l["qty"] for l in r["lots"])) if r["lots"] else "none, all back")],
                  columns=["Item", "Qty", "Out", "Back", "Days", "Rate a day", "Rent", "Status"], rows=rows,
                  note="Rent = qty x rate x days (at least 1 day). Units still out are charged up to today.")


def run(v: dict, today: date) -> Result:
    action = clean(v.get("action")) or DUE
    if action not in ACTIONS:
        fail("Choose what to do.")
    adding = action.startswith("Add: ")
    path = book_path(v.get("book"), must_exist=not adding)
    book = load(path, today) if path.is_file() else {}
    done = ""
    no = None
    if adding:
        k = action[5:]
        if k != OUT and not book:
            fail("The book has no rentals yet. Start with Add: Rent out.")
        row = new_row(v, k, book, today)
        n = add_checked(path, COLUMNS, row, lambda p: load(p, today))
        book = load(path, today)
        no = row["Rental no"]
        done = f"Added to row {n}: {k} for rental {no}. "
    if not book:
        fail(f"The book {path.name} has no rentals yet.")
    if action == STATEMENT or adding:
        no = no or (rental_no(v.get("rental")) if clean(v.get("rental")) else None)
        if no is None:
            fail("Enter the rental number to see its bill, e.g. R-12.")
        if no not in book:
            fail(f"There is no rental {no} in this book.")
        res = statement(book[no], today)
        res.note = done + res.note
        return res
    out = [(r, l) for r in book.values() for l in r["lots"]]
    to_collect = sum(r["balance"] for r in book.values() if r["balance"] > 0)
    late = [(r, l) for r, l in out if l["due"] < today]
    if action == DUE:
        out.sort(key=lambda t: (t[1]["due"], t[0]["no"]))
        rows = [[r["no"], r["customer"], r["phone"], l["item"], l["qty"], show_date(l["out"]), show_date(l["due"]),
                 max(0, (today - l["due"]).days), balance_text(r["balance"])] for r, l in out]
        cols = ["Rental", "Customer", "Phone", "Item", "Qty", "Out", "Due back", "Days late", "Balance"]
    else:
        rs_ = sorted(book.values(), key=lambda r: (r["start"], r["no"]))
        rows = [[r["no"], r["customer"], show_date(r["start"]), sum(l["qty"] for l in r["lots"]),
                 rs(r["rent_done"] + r["rent_open"] + r["extra"]), rs(r["deposit"] + r["paid"]),
                 balance_text(r["balance"])] for r in rs_]
        cols = ["Rental", "Customer", "Started", "Items out", "Charges", "Deposit + paid", "Balance"]
    return Result(items=[("Items out now", str(sum(l["qty"] for _, l in out))),
                         ("Late (past due date)", f"{sum(l['qty'] for _, l in late)} in {len({r['no'] for r, _ in late})} rental(s)"),
                         ("Due back today", str(sum(l["qty"] for _, l in out if l["due"] == today))),
                         ("Total to collect", rs(to_collect)),
                         ("Open rentals", str(sum(1 for r in book.values() if r["lots"])))],
                  columns=cols, rows=rows,
                  note=done + "Balances include rent up to today for items still out.")
