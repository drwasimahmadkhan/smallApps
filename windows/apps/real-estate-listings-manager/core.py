"""Real Estate Listings Manager core: an agent's or owner's list of properties, kept in a CSV book.

Each row of the book is either a "New listing" (all its details) or an "Update" of an existing listing (only the
details that changed: usually the status or the asking price). Rows are only ever added, never rewritten, so the
book is also the history of every listing: when it was listed, each price cut and when it was sold or rented.
The current state of a listing is its new-listing row with every later update applied in date order.

Prices are whole rupees and may be typed the Pakistani way ("2.5 crore", "85 lakh", "1 crore 20 lakh") or as
digits ("2,50,00,000" or "25,000,000"); 1 lakh = 100,000 and 1 crore = 10,000,000 rupees. For rent listings
the price is the monthly rent. Price per unit is the price divided by the size in the unit the listing uses
(marla, kanal, square feet...); sizes in different units are never converted, because a marla is not the
same number of square feet everywhere.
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


# ---------- the listings ----------
from smallapps_win.spec import Result  # noqa: E402

COLUMNS = ["Date", "Listing", "Change", "Title", "Type", "Purpose", "City", "Area", "Size", "Unit", "Bedrooms",
           "Bathrooms", "Price", "Status", "Contact", "Note"]
DETAILS = ["Title", "Type", "Purpose", "City", "Area", "Size", "Unit", "Bedrooms", "Bathrooms", "Price", "Status",
           "Contact", "Note"]
NEW, UPDATE = "New listing", "Update"
SHOW, ADD, CHANGE, HISTORY = ("Show listings", "Add a new listing", "Update a listing (status, price...)",
                              "Show one listing's history")
ACTIONS = [SHOW, ADD, CHANGE, HISTORY]
TYPES = ["House", "Flat", "Plot", "Shop", "Office", "Farmhouse", "Other"]
PURPOSES = ["Sale", "Rent"]
UNITS = ["Marla", "Kanal", "Sq ft", "Sq yd", "Acre"]
AVAILABLE, OFFER, SOLD, RENTED, WITHDRAWN = "Available", "Under offer", "Sold", "Rented", "Withdrawn"
STATUSES = [AVAILABLE, OFFER, SOLD, RENTED, WITHDRAWN]
ACTIVE = "Active (available or under offer)"
WHICH = [ACTIVE, "All", *STATUSES]
FOR_ANY, FOR_SALE, FOR_RENT = "Sale and rent", "Sale only", "Rent only"
NO_CHANGE = "(no change)"
MAX_SIZE = 1_000_000
LAKH, CRORE = 100_000, 10_000_000
_ID = re.compile(r"L-(\d{1,6})", re.IGNORECASE)
_ALIASES = {"flat": "Flat", "apartment": "Flat", "house": "House", "home": "House", "plot": "Plot", "shop": "Shop",
            "office": "Office", "farmhouse": "Farmhouse", "farm house": "Farmhouse", "other": "Other",
            "sale": "Sale", "sell": "Sale", "for sale": "Sale", "rent": "Rent", "for rent": "Rent", "rental": "Rent",
            "marla": "Marla", "marlas": "Marla", "kanal": "Kanal", "kanals": "Kanal", "sq ft": "Sq ft",
            "sqft": "Sq ft", "square feet": "Sq ft", "sq yd": "Sq yd", "sq yards": "Sq yd", "square yards": "Sq yd",
            "acre": "Acre", "acres": "Acre"}


def choice(value, label: str, options: list[str]) -> str:
    k = key(value)
    if not k or k == key(NO_CHANGE):
        fail(f"Choose the {label.lower()}: {', '.join(options)}.")
    for o in options:
        if key(o) == k or _ALIASES.get(k) == o:
            return o
    fail(f"{label} \"{clean(value)}\" should be one of: {', '.join(options)}.")


def price(value, label: str = "Price") -> int:
    """'2.5 crore', '85 lakh', '1 crore 20 lakh', 'Rs 45,000' or '2,50,00,000' -> whole rupees."""
    s = clean(value).lower()
    s = re.sub(r"^(rs\.?|pkr)\s*", "", s)
    s = re.sub(r"\s*/-$", "", s)
    if not s:
        fail(f"Enter the {label.lower()}.")
    m = re.fullmatch(r"(?:([0-9.,]+)\s*(?:crore|cr)\b)?\s*(?:([0-9.,]+)\s*(?:lakh|lac|lakhs|lacs)\b)?", s)
    if m and (m.group(1) or m.group(2)):
        total = Decimal(0)
        for part, unit, name in ((m.group(1), CRORE, "crore"), (m.group(2), LAKH, "lakh")):
            if part:
                total += Decimal(str(number(part, f"{label} ({name})", minimum=0, maximum=10 ** 6))) * unit
        n = total
    else:
        n = Decimal(str(number(s, label, minimum=0, maximum=MAX_AMOUNT)))
    n = n.quantize(Decimal(1), rounding=ROUND_HALF_UP)
    if n <= 0:
        fail(f"{label} must be more than 0.")
    if n > MAX_AMOUNT:
        fail(f"{label} is too large (at most Rs {MAX_AMOUNT:,}).")
    return int(n)


def words(rupees: int) -> str:
    """12,000,000 -> '1.2 crore'; 8,500,000 -> '85 lakh'; '' below 1 lakh."""
    for unit, name in ((CRORE, "crore"), (LAKH, "lakh")):
        if rupees >= unit:
            q = (Decimal(rupees) / unit).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP).normalize()
            approx = "" if Decimal(rupees) / unit == q else "about "
            return f"{approx}{q:f} {name}"
    return ""


def show_price(rupees: int, purpose: str = "Sale") -> str:
    w = words(rupees)
    return f"Rs {rupees:,}" + (f" ({w})" if w else "") + (" a month" if purpose == "Rent" else "")


def size_of(value, label: str = "Size") -> str:
    n = number(clean(value), label, minimum=0, maximum=MAX_SIZE)
    if n <= 0:
        fail(f"{label} must be more than 0.")
    return format(Decimal(clean(value).replace(",", "")).normalize(), "f")   # "10.50" -> "10.5", never "1E+1"


def rooms(value, label: str) -> str:
    t = clean(value)
    if not t:
        return ""
    return str(int(number(t, label, minimum=0, maximum=100, integer=True)))


def listing_id(value) -> str:
    t = clean(value).upper()
    if not t:
        fail("Type the listing number, such as L-001 (see Show listings).")
    if t.isdigit():
        t = f"L-{int(t):03d}"
    m = _ID.fullmatch(t)
    if not m:
        fail(f"\"{clean(value)}\" is not a listing number. They look like L-001.")
    return f"L-{int(m.group(1)):03d}"


def contact_of(value) -> str:
    t = clean(value)
    if t.startswith("+"):
        fail("Write the phone without a leading + (for example 0300-1234567 or 0092 300 1234567): "
             "Excel would read +92... as a formula.")
    return text(t, "Contact", required=False)


def check_details(d: dict) -> dict:
    """Checked, normalised listing details (raises with a friendly message)."""
    out = {"Title": text(d["Title"], "Title"), "Type": choice(d["Type"], "Type", TYPES),
           "Purpose": choice(d["Purpose"], "Purpose", PURPOSES), "City": text(d["City"], "City"),
           "Area": text(d.get("Area", ""), "Area", required=False),
           "Size": size_of(d["Size"]), "Unit": choice(d["Unit"], "Unit", UNITS),
           "Bedrooms": rooms(d.get("Bedrooms", ""), "Bedrooms"), "Bathrooms": rooms(d.get("Bathrooms", ""), "Bathrooms"),
           "Price": price(d["Price"]), "Status": choice(d.get("Status") or AVAILABLE, "Status", STATUSES),
           "Contact": contact_of(d.get("Contact", "")), "Note": text(d.get("Note", ""), "Note", required=False)}
    if out["Purpose"] == "Sale" and out["Status"] == RENTED:
        fail("A listing for sale cannot be Rented. Use Sold, or change the purpose to Rent.")
    if out["Purpose"] == "Rent" and out["Status"] == SOLD:
        fail("A listing for rent cannot be Sold. Use Rented, or change the purpose to Sale.")
    return out


def load(path: Path) -> dict[str, dict]:
    """{listing id: current details + history}, built from every row in date order."""
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    events = []
    for n, e in rows:
        events.append((at_row(n, parse_date, e["Date"], "Date", month_first=mf), n, e))
    events.sort(key=lambda x: (x[0], x[1]))
    listings: dict[str, dict] = {}
    for d, n, e in events:
        lid = at_row(n, listing_id, e["Listing"])
        change = key(e["Change"])
        if change == key(NEW):
            if lid in listings:
                fail(f"Row {n} of the book: listing {lid} is listed twice. Use an Update row to change it.")
            det = at_row(n, check_details, e)
            listings[lid] = {**det, "id": lid, "listed": d, "closed": d if det["Status"] in (SOLD, RENTED) else None,
                             "history": [(d, n, "Listed: " + show_price(det["Price"], det["Purpose"]) + ", " + det["Status"])]}
        elif change == key(UPDATE):
            if lid not in listings:
                fail(f"Row {n} of the book: there is no earlier new-listing row for {lid}.")
            cur = listings[lid]
            merged = {k: (e[k] if clean(e[k]) else cur[k]) for k in DETAILS}
            merged["Price"] = e["Price"] if clean(e["Price"]) else str(cur["Price"])
            det = at_row(n, check_details, merged)
            what = []
            for k in DETAILS:
                if clean(e[k]) and str(det[k]) != str(cur[k]):
                    what.append(f"{k} {show_price(cur[k], cur['Purpose']) if k == 'Price' else cur[k] or '-'} "
                                f"\u2192 {show_price(det[k], det['Purpose']) if k == 'Price' else det[k]}")
            if det["Status"] in (SOLD, RENTED) and cur["Status"] not in (SOLD, RENTED):
                closed = d
            elif det["Status"] in (SOLD, RENTED):
                closed = cur["closed"]
            else:
                closed = None
            cur.update(det, closed=closed)
            cur["history"].append((d, n, "; ".join(what) or "no change"))
        else:
            fail(f"Row {n} of the book: Change \"{e['Change']}\" should be \"{NEW}\" or \"{UPDATE}\".")
    return listings


def per_unit(l: dict) -> str:
    size = Decimal(l["Size"])
    each = (Decimal(l["Price"]) / size).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    unit = l["Unit"].lower() if l["Unit"] in ("Marla", "Kanal", "Acre") else l["Unit"]
    return f"Rs {int(each):,} per {unit}"


def days_listed(l: dict, today: date) -> int:
    return ((l["closed"] or today) - l["listed"]).days


def new_listing(v: dict, today: date, listings: dict) -> dict:
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    det = check_details({"Title": v.get("title"), "Type": v.get("type"), "Purpose": v.get("purpose"),
                         "City": v.get("city"), "Area": v.get("area"), "Size": v.get("size"), "Unit": v.get("unit"),
                         "Bedrooms": v.get("bedrooms"), "Bathrooms": v.get("bathrooms"), "Price": v.get("price"),
                         "Status": v.get("status") if v.get("status") not in (None, "", NO_CHANGE) else AVAILABLE,
                         "Contact": v.get("contact"), "Note": v.get("note")})
    same = [l["id"] for l in listings.values() if key(l["Title"]) == key(det["Title"])
            and key(l["City"]) == key(det["City"]) and l["Status"] in (AVAILABLE, OFFER)]
    if same:
        fail(f"{same[0]} is already an active listing called \"{det['Title']}\" in {det['City']}. "
             "Update it instead, or give the new one a different title.")
    n = max((int(k[2:]) for k in listings), default=0) + 1
    if n > 999_999:
        fail("This book is full. Start a new book file.")
    return {"Date": show_date(d), "Listing": f"L-{n:03d}", "Change": NEW,
            **{k: (str(det[k])) for k in DETAILS}}


def update_row(v: dict, today: date, listings: dict) -> dict:
    lid = listing_id(v.get("listing"))
    if lid not in listings:
        close = difflib.get_close_matches(lid, list(listings), n=3, cutoff=0.6)
        fail(f"There is no listing {lid} in this book." + (f" Did you mean {', '.join(close)}?" if close else ""))
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    if d < listings[lid]["listed"]:
        fail(f"{lid} was listed on {show_date(listings[lid]['listed'])}; an update cannot be dated before that.")
    row = {"Date": show_date(d), "Listing": lid, "Change": UPDATE}
    given = {"Title": v.get("title"), "Type": v.get("type"), "Purpose": v.get("purpose"), "City": v.get("city"),
             "Area": v.get("area"), "Size": v.get("size"), "Unit": v.get("unit"), "Bedrooms": v.get("bedrooms"),
             "Bathrooms": v.get("bathrooms"), "Price": v.get("price"), "Status": v.get("status"),
             "Contact": v.get("contact"), "Note": v.get("note")}
    for k, val in given.items():
        t = clean(val)
        if t and t != NO_CHANGE:
            row[k] = t if k != "Price" else str(price(t))
    if len(row) == 3:
        fail(f"Nothing to change for {lid}. Fill in the new status, price or other details (empty ones stay as they are).")
    cur = listings[lid]
    if all(str(check_details({**{k: str(cur[k]) for k in DETAILS}, **{k: row[k] for k in row if k in DETAILS}})[k])
           == str(cur[k]) for k in row if k in DETAILS):
        fail(f"{lid} already has these details; nothing was changed.")
    return row


def table(listings: list[dict], today: date) -> list[list]:
    return [[l["id"], l["Title"], l["Type"], l["Purpose"], ", ".join(x for x in (l["Area"], l["City"]) if x),
             f"{l['Size']} {l['Unit'].lower() if l['Unit'] in ('Marla', 'Kanal', 'Acre') else l['Unit']}",
             l["Bedrooms"] or "-", show_price(l["Price"], l["Purpose"]), per_unit(l), l["Status"],
             show_date(l["listed"]), days_listed(l, today)] for l in listings]


COLS = ["Listing", "Title", "Type", "For", "Where", "Size", "Beds", "Price", "Per unit", "Status", "Listed",
        "Days listed"]


def matches(l: dict, which: str, purpose: str, words_: list[str], max_price: int | None, min_beds: int | None) -> bool:
    if which == ACTIVE and l["Status"] not in (AVAILABLE, OFFER):
        return False
    if which in STATUSES and l["Status"] != which:
        return False
    if purpose == FOR_SALE and l["Purpose"] != "Sale" or purpose == FOR_RENT and l["Purpose"] != "Rent":
        return False
    hay = " ".join([l["id"], l["Title"], l["Type"], l["City"], l["Area"], l["Contact"], l["Note"]]).casefold()
    if any(w not in hay for w in words_):
        return False
    if max_price is not None and l["Price"] > max_price:
        return False
    if min_beds is not None and int(l["Bedrooms"] or 0) < min_beds:
        return False
    return True


def run(v: dict, today: date) -> Result:
    action = v.get("action") or SHOW
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != ADD)
    listings = load(path) if path.exists() else {}
    note = ""
    if action == ADD:
        row = new_listing(v, today, listings)
        n = add_checked(path, COLUMNS, row, load)
        listings = load(path)
        l = listings[row["Listing"]]
        note = f"Added {l['id']} to row {n}: {l['Title']}, {show_price(l['Price'], l['Purpose'])}. "
    elif action == CHANGE:
        row = update_row(v, today, listings)
        n = add_checked(path, COLUMNS, row, load)
        listings = load(path)
        note = f"Updated {row['Listing']} (row {n}): {listings[row['Listing']]['history'][-1][2]}. "
    if not listings:
        fail(f"The book {path.name} has no listings yet.")
    if action == HISTORY:
        lid = listing_id(v.get("listing"))
        if lid not in listings:
            fail(f"There is no listing {lid} in this book.")
        l = listings[lid]
        return Result(items=[(l["id"], f"{l['Title']} - {l['Status']}"), ("Price", show_price(l["Price"], l["Purpose"])),
                             ("Per unit", per_unit(l)), ("Where", ", ".join(x for x in (l["Area"], l["City"]) if x)),
                             ("Listed", f"{show_date(l['listed'])} ({days_listed(l, today)} days"
                                        f"{' until ' + l['Status'].lower() if l['closed'] else ' so far'})"),
                             ("Contact", l["Contact"] or "-")],
                      columns=["Date", "Row", "What happened"], rows=[[show_date(d), n, w] for d, n, w in l["history"]],
                      note=note + "Every change is a row in the book, so this is the full record.")
    which = v.get("which") or ACTIVE
    if which not in WHICH:
        fail("Choose which listings to show.")
    purpose = v.get("for") or FOR_ANY
    if purpose not in (FOR_ANY, FOR_SALE, FOR_RENT):
        fail("Choose sale, rent or both.")
    terms = [t.casefold() for t in clean(v.get("find")).split()][:20]
    mp = clean(v.get("max_price"))
    max_price = price(mp, "Price up to") if mp else None
    mb = clean(v.get("min_beds"))
    min_beds = int(number(mb, "Bedrooms at least", minimum=0, maximum=100, integer=True)) if mb else None
    allv = list(listings.values())
    shown = [l for l in allv if matches(l, which, purpose, terms, max_price, min_beds)]
    shown.sort(key=lambda l: (STATUSES.index(l["Status"]), l["Price"], l["id"]))
    active_sale = [l for l in allv if l["Status"] in (AVAILABLE, OFFER) and l["Purpose"] == "Sale"]
    closed = [l for l in allv if l["closed"]]
    avg_days = round(sum(days_listed(l, today) for l in closed) / len(closed)) if closed else None
    return Result(items=[("Listings shown", f"{len(shown)} of {len(allv)}"),
                         ("Active for sale", f"{len(active_sale)} worth {show_price(sum(l['Price'] for l in active_sale))}"),
                         ("Active for rent", str(sum(1 for l in allv if l['Status'] in (AVAILABLE, OFFER) and l['Purpose'] == 'Rent'))),
                         ("Under offer", str(sum(1 for l in allv if l["Status"] == OFFER))),
                         ("Sold or rented", f"{len(closed)}" + (f", {avg_days} days on average" if closed else ""))],
                  columns=COLS, rows=table(shown, today),
                  note=note + f"The book is {path}; every change is added as a new row, so it is also the history.")
