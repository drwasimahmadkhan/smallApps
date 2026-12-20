"""Rent Collection Manager core: tenants, the rent each owes month by month, and receipts for payments.

The book is a CSV file (Date, Tenant, Property, Entry, Amount, Receipt, Note) that the app adds rows to and
that can also be opened in Excel. Entries:
  Moved in          the tenancy starts; Amount = the monthly rent
  Rent changed      a new monthly rent from that date (the yearly increase, say)
  Payment received  money received, with its receipt number (numbered 1, 2, 3... unless typed)
  Other charge      something else the tenant owes (a bill share, a repair)
  Security deposit  deposit received; kept apart from the rent and shown when the tenant moves out
  Moved out         no more rent falls due after this date
Rent is paid in advance: one month's rent falls due on the move-in date and then on the same day of every
later month (on the month's last day when it is shorter, so 31 Jan gives 28 Feb). The rent of a month is the
rent in force on its due date. A month that has started is owed in full (no part months).
Balance = rent fallen due + other charges - payments; a negative balance is an advance. Amounts are kept in
whole paisa so totals never drift.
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

import calendar

from smallapps_win.spec import Result

COLUMNS = ["Date", "Tenant", "Property", "Entry", "Amount", "Receipt", "Note"]
MOVE_IN, RENT_CHANGE, PAID, CHARGE, DEPOSIT, MOVE_OUT = ("Moved in", "Rent changed", "Payment received",
                                                         "Other charge", "Security deposit", "Moved out")
_WORDS = {MOVE_IN: {"moved in", "move in", "tenancy start", "start"},
          RENT_CHANGE: {"rent changed", "rent change", "new rent", "increase"},
          PAID: {"payment received", "payment", "paid", "received"},
          CHARGE: {"other charge", "charge", "bill", "repair"},
          DEPOSIT: {"security deposit", "deposit", "advance deposit"},
          MOVE_OUT: {"moved out", "move out", "vacated", "left"}}
DUE, RECEIVE, ADD_TENANT, NEW_RENT, ADD_CHARGE, ADD_DEPOSIT, STATEMENT, LEAVE = (
    "Rent due (all tenants)", "Receive rent (receipt)", "Add a tenant (moved in)", "Change the rent",
    "Add an other charge", "Record the security deposit", "Tenant statement", "Tenant moved out")
ACTIONS = [DUE, RECEIVE, ADD_TENANT, NEW_RENT, ADD_CHARGE, ADD_DEPOSIT, STATEMENT, LEAVE]
MAX_RENT = 10_000_000  # rupees a month
MAX_MONTHS = 1200      # 100 years of rent rows is plenty


def entry_kind(value) -> str:
    k = key(value)
    for kind, ws in _WORDS.items():
        if k in ws:
            return kind
    fail(f"Entry \"{clean(value)}\" should be one of: {', '.join(_WORDS)}.")


def amount(value, label: str = "Amount") -> int:
    p = money(value, label)
    if p > MAX_RENT * 100:
        fail(f"{label} must be at most Rs {MAX_RENT:,}.")
    return p


def receipt_no(value, label: str = "Receipt number") -> str:
    t = clean(value)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9/-]{0,19}", t):
        fail(f"{label} \"{t}\" should be a number like 125 (letters, digits, - and / only).")
    return t


def nth_due(start: date, n: int) -> date:
    """The due date n months after `start`, on the same day (or the month's last day when it is shorter)."""
    y, m = divmod(start.month - 1 + n, 12)
    y, m = start.year + y, m + 1
    return date(y, m, min(start.day, calendar.monthrange(y, m)[1]))


def load(path: Path) -> list[dict]:
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    out = []
    for n, e in rows:
        kind = at_row(n, entry_kind, e["Entry"])
        out.append({"row": n, "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf),
                    "name": at_row(n, text, e["Tenant"], "Tenant"),
                    "place": at_row(n, text, e["Property"], "Property", required=kind == MOVE_IN, max_len=60),
                    "kind": kind, "amount": at_row(n, amount, e["Amount"]) if kind != MOVE_OUT else 0,
                    "receipt": at_row(n, receipt_no, e["Receipt"]) if kind == PAID and clean(e["Receipt"]) else "",
                    "note": e["Note"]})
    out.sort(key=lambda x: (x["date"], x["row"]))
    tenants(out, None)
    return out


def tenants(entries: list[dict], today: date | None) -> dict[str, dict]:
    """{tenant key: account}. Checks the order of entries; with `today`, also works out the rent due so far."""
    out: dict[str, dict] = {}
    receipts: dict[str, int] = {}
    for e in entries:
        k = key(e["name"])
        t = out.get(k)
        where = f"Row {e['row']} of the book: "
        if e["receipt"]:
            if key(e["receipt"]) in receipts:
                fail(where + f"receipt {e['receipt']} is already used in row {receipts[key(e['receipt'])]}.")
            receipts[key(e["receipt"])] = e["row"]
        if e["kind"] == MOVE_IN:
            if t and not t["out"]:
                fail(where + f"{e['name']} moved in again, but has not moved out.")
            if t:
                fail(where + f"{e['name']} is already in the book from an earlier tenancy. Give the new tenancy its "
                             "own name, e.g. add the year.")
            for o in out.values():
                if not o["out"] and key(o["place"]) == key(e["place"]):
                    fail(where + f"{o['place']} is still let to {o['name']}. Mark them moved out first.")
            out[k] = t = {"name": e["name"], "place": e["place"], "start": e["date"], "rents": [(e["date"], e["amount"])],
                          "out": None, "paid": 0, "charges": 0, "deposit": 0, "entries": [], "last_paid": None}
        elif not t:
            fail(where + f"{e['name']} has no \"Moved in\" row before this one.")
        elif t["out"] and e["kind"] in (RENT_CHANGE, MOVE_OUT):
            fail(where + f"{t['name']} moved out on {show_date(t['out'])}.")
        elif e["kind"] == RENT_CHANGE:
            t["rents"].append((e["date"], e["amount"]))
        elif e["kind"] == PAID:
            t["paid"] += e["amount"]
            t["last_paid"] = e["date"]
        elif e["kind"] == CHARGE:
            t["charges"] += e["amount"]
        elif e["kind"] == DEPOSIT:
            t["deposit"] += e["amount"]
        elif e["kind"] == MOVE_OUT:
            t["out"] = e["date"]
        t["entries"].append(e)
    if today is not None:
        for t in out.values():
            t["months"] = rent_months(t, today)
            t["rent_due"] = sum(r for _, r in t["months"])
            t["balance"] = t["rent_due"] + t["charges"] - t["paid"]
            t["rent"] = t["rents"][-1][1]
            t["rent_since"] = t["rents"][-1][0]
            t["next_due"] = None if t["out"] else nth_due(t["start"], len(t["months"]))
    return out


def rent_now(t: dict, d: date) -> int:
    return [r for since, r in t["rents"] if since <= d][-1]


def rent_months(t: dict, today: date) -> list[tuple[date, int]]:
    """[(due date, rent)] for every month that has started by today (and before moving out)."""
    out = []
    n = 0
    while True:
        due = nth_due(t["start"], n)
        if due > today or (t["out"] and due >= t["out"]):
            return out
        out.append((due, rent_now(t, due)))
        n += 1
        if n > MAX_MONTHS:
            fail(f"{t['name']}'s tenancy is longer than {MAX_MONTHS // 12} years; check the move-in date.")


def months_behind(t: dict) -> str:
    """How many of the latest months the balance covers: 'Nov-2026, Dec-2026' or '3 months (Oct to Dec-2026)'."""
    left = t["rent_due"] - t["paid"]  # payments count against rent first
    behind = []
    for due, rent in reversed(t["months"]):
        if left <= 0:
            break
        behind.append((due, rent, min(left, rent)))
        left -= rent
    behind.reverse()
    if not behind:
        return ""
    def name(d):
        return f"{MONTHS[d.month - 1].title()}-{d.year}"
    parts = [name(d) + (" (part)" if owed < rent else "") for d, rent, owed in behind]
    return ", ".join(parts) if len(parts) <= 3 else f"{len(parts)} months ({parts[0]} to {parts[-1]})"


def balance_text(paisa: int) -> str:
    return f"{rs(paisa)} due" if paisa > 0 else f"{rs(-paisa)} advance" if paisa < 0 else "Clear"


def due_list(entries: list[dict], today: date) -> Result:
    ts = tenants(entries, today)
    shown = sorted(ts.values(), key=lambda t: (t["out"] is not None, -t["balance"], key(t["name"])))
    owing = [t for t in shown if t["balance"] > 0]
    current = [t for t in shown if not t["out"]]
    rows = [[t["name"], t["place"], rs(t["rent"]), show_date(t["rent_since"]), balance_text(t["balance"]),
             months_behind(t), show_date(t["last_paid"]) if t["last_paid"] else "none",
             show_date(t["next_due"]) if t["next_due"] else f"moved out {show_date(t['out'])}"] for t in shown]
    this_month = sum(e["amount"] for e in entries if e["kind"] == PAID and (e["date"].year, e["date"].month)
                     == (today.year, today.month))
    return Result(items=[("Total due", rs(sum(t["balance"] for t in owing))),
                         ("Tenants who owe", f"{len(owing)} of {len(shown)}"),
                         ("Monthly rent of current tenants", rs(sum(t["rent"] for t in current))),
                         (f"Received in {MONTHS[today.month - 1].title()}-{today.year}", rs(this_month)),
                         ("Security deposits held", rs(sum(t["deposit"] for t in current)))],
                  columns=["Tenant", "Property", "Monthly rent", "Rent since", "Balance", "Months behind",
                           "Last payment", "Next rent due"],
                  rows=rows, note="Most owed first. Rent is counted for every month that has started, paid in advance.")


def statement(entries: list[dict], who: str, today: date) -> Result:
    ts = tenants(entries, today)
    k = find_name(who, {k: t["name"] for k, t in ts.items()}, "tenant")
    t = ts[k]
    lines = [(due, 0, f"Rent for {MONTHS[due.month - 1].title()}-{due.year}", rent, 0, "") for due, rent in t["months"]]
    for e in t["entries"]:
        if e["kind"] == PAID:
            lines.append((e["date"], 1, f"Payment, receipt {e['receipt']}" if e["receipt"] else "Payment", 0,
                          e["amount"], e["note"]))
        elif e["kind"] == CHARGE:
            lines.append((e["date"], 1, "Other charge", e["amount"], 0, e["note"]))
        else:
            what = {MOVE_IN: f"Moved in, rent {rs(e['amount'])}", RENT_CHANGE: f"Rent changed to {rs(e['amount'])}",
                    DEPOSIT: f"Security deposit {rs(e['amount'])} (kept apart)", MOVE_OUT: "Moved out"}[e["kind"]]
            lines.append((e["date"], -1 if e["kind"] in (MOVE_IN, RENT_CHANGE) else 1, what, 0, 0, e["note"]))
    lines.sort(key=lambda x: (x[0], x[1]))
    bal, rows = 0, []
    for d, _, what, owed, paid, note in lines:
        bal += owed - paid
        rows.append([show_date(d), what, rs(owed) if owed else "", rs(paid) if paid else "", balance_text(bal), note])
    items = [(t["name"], balance_text(t["balance"])), ("Property", t["place"]),
             ("Rent", f"{rs(t['rent'])} a month since {show_date(t['rent_since'])}"),
             ("Rent fallen due", f"{rs(t['rent_due'])} ({len(t['months'])} months)"),
             ("Other charges", rs(t["charges"])), ("Paid", rs(t["paid"])), ("Security deposit", rs(t["deposit"]))]
    if t["out"]:
        settle = t["balance"] - t["deposit"]
        items.append(("After the deposit", f"tenant pays {rs(settle)}" if settle > 0 else
                      f"return {rs(-settle)} to the tenant" if settle < 0 else "nothing to settle"))
    else:
        items.append(("Next rent due", f"{show_date(t['next_due'])}: {rs(rent_now(t, t['next_due']))}"))
    return Result(items=items, columns=["Date", "Entry", "Owed", "Paid", "Balance", "Note"], rows=rows)


def next_receipt(entries: list[dict]) -> str:
    nums = [int(e["receipt"]) for e in entries if e["receipt"].isdigit()]
    return str(max(nums, default=0) + 1)


def add(path: Path, entries: list[dict], v: dict, action: str, d: date, today: date, landlord: str) -> Result:
    ts = tenants(entries, today)
    note = text(v.get("note"), "Note", required=False)
    if action == ADD_TENANT:
        who = text(v.get("tenant"), "Tenant name")
        if key(who) in ts:
            fail(f"{ts[key(who)]['name']} is already in the book. Give a new tenancy its own name, e.g. add the year.")
        place = text(v.get("place"), "Property", max_len=60)
        for o in ts.values():
            if not o["out"] and key(o["place"]) == key(place):
                fail(f"{o['place']} is still let to {o['name']}. Mark them moved out first.")
        row = {"Date": show_date(d), "Tenant": who, "Property": place,
               "Entry": MOVE_IN, "Amount": plain(amount(v.get("amount"), "Monthly rent (Rs)")), "Note": note}
        n = add_checked(path, COLUMNS, row, load)
        res = statement(load(path), who, today)
        res.items.insert(0, ("Done", f"Row {n}: {who} moved into {row['Property']} on {show_date(d)}"))
        res.note = "Add the security deposit with Record the security deposit, if one was paid."
        return res
    if not ts:
        fail("The book has no tenants yet. Add a tenant first.")
    k = find_name(text(v.get("tenant"), "Tenant name"), {k: t["name"] for k, t in ts.items()}, "tenant")
    t = ts[k]
    if d < t["start"]:
        fail(f"{t['name']} moved in on {show_date(t['start'])}, after {show_date(d)}.")
    kind = {RECEIVE: PAID, NEW_RENT: RENT_CHANGE, ADD_CHARGE: CHARGE, ADD_DEPOSIT: DEPOSIT, LEAVE: MOVE_OUT}[action]
    if t["out"] and kind in (RENT_CHANGE, MOVE_OUT):
        fail(f"{t['name']} moved out on {show_date(t['out'])}.")
    amt = 0
    if kind != MOVE_OUT:
        amt = amount(v.get("amount"), "Monthly rent (Rs)" if kind == RENT_CHANGE else "Amount (Rs)")
    if kind == RENT_CHANGE and amt == rent_now(t, d):
        fail(f"{t['name']}'s rent is already {rs(amt)}.")
    rno = ""
    if kind == PAID:
        rno = receipt_no(v.get("receipt")) if clean(v.get("receipt")) else next_receipt(entries)
        if any(key(e["receipt"]) == key(rno) for e in entries):
            fail(f"Receipt {rno} is already used. Leave the receipt number empty to use the next one.")
    row = {"Date": show_date(d), "Tenant": t["name"], "Property": t["place"], "Entry": kind,
           "Amount": plain(amt) if amt else "", "Receipt": rno, "Note": note}
    n = add_checked(path, COLUMNS, row, load)
    res = statement(load(path), t["name"], today)
    after = tenants(load(path), today)[k]
    done = {PAID: f"payment of {rs(amt)} from {t['name']}, receipt {rno}",
            RENT_CHANGE: f"{t['name']}'s rent is {rs(amt)} a month from {show_date(d)}",
            CHARGE: f"other charge of {rs(amt)} added for {t['name']}",
            DEPOSIT: f"security deposit of {rs(amt)} from {t['name']}",
            MOVE_OUT: f"{t['name']} moved out on {show_date(d)}"}[kind]
    res.items.insert(0, ("Done", f"Row {n}: {done}"))
    if kind == PAID:
        res.text = "\n".join(([landlord.upper()] if landlord else []) + [
            f"RENT RECEIPT No. {rno}", f"Date: {show_date(d)}", f"Received from: {t['name']}",
            f"Property: {t['place']}", f"Amount: {rs(amt)}", f"In words: {words(amt)}",
            f"Balance before: {balance_text(t['balance'])}", f"Balance now: {balance_text(after['balance'])}"]
            + ([f"Rent now due for: {months_behind(after)}"] if months_behind(after) else []) + [
            "", "Received by: ____________________"])
        res.note = "Copy the receipt to print it, or paste it into a message to the tenant."
    return res


def run(v: dict, today: date) -> Result:
    action = v.get("action") or DUE
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != ADD_TENANT)
    entries = load(path)
    if action != ADD_TENANT and not entries:
        fail(f"The book {path.name} has no tenants yet. Start with Add a tenant.")
    if action == DUE:
        return due_list(entries, today)
    if action == STATEMENT:
        who = clean(v.get("tenant"))
        if not who:
            fail("Type the tenant's name to see their statement.")
        return statement(entries, who, today)
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    landlord = text(v.get("landlord"), "Landlord name", required=False, max_len=80)
    return add(path, entries, v, action, d, today, landlord)
