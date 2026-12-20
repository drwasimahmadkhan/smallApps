"""Loyalty Points Tracker core: points each customer earns on purchases, redeems and still holds.

The book is a CSV file (Date, Customer, Entry, Amount, Points, Note) that the app adds rows to and
that can also be opened in Excel. Points for a purchase = whole points of amount x (points per Rs 100)
/ 100, rounded down (Rs 250 at 1 point per Rs 100 earns 2 points). The points are written into the book
when the purchase is added, so changing the rule later never changes points already earned.
Balance = earned + bonus - redeemed; a redemption larger than the balance is refused. The value of the
points still held (what the shop owes in discounts) = balance x the value of one point.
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

COLUMNS = ["Date", "Customer", "Entry", "Amount", "Points", "Note"]
PURCHASE, REDEEM, BONUS = "Purchase", "Redeem", "Bonus"
SHOW, BUY, USE, GIVE = "Show points", "Add a purchase", "Redeem points", "Give bonus points"
MAX_POINTS = 10_000_000


def entry_kind(value) -> str:
    k = key(value)
    for kind, words in ((PURCHASE, {"purchase", "sale", "bought"}), (REDEEM, {"redeem", "redeemed", "used"}),
                        (BONUS, {"bonus", "gift", "adjustment"})):
        if k in words:
            return kind
    fail(f"Entry \"{clean(value)}\" should be {PURCHASE}, {REDEEM} or {BONUS}.")


def points(value, label: str = "Points", *, allow_zero: bool = False) -> int:
    p = number(clean(value), label, minimum=0, maximum=MAX_POINTS, integer=True)
    if not p and not allow_zero:
        fail(f"{label} must be greater than 0.")
    return int(p)


def rule(value) -> Fraction:
    number(clean(value), "Points per Rs 100", maximum=100, positive=True)
    d = Decimal(clean(value).replace(",", ""))
    if d != d.quantize(Decimal("0.01")):
        fail("Points per Rs 100 can have at most 2 decimals.")
    return Fraction(d)


def earned(amount_paisa: int, per_100: Fraction) -> int:
    """Whole points, rounded down: paisa / 10,000 = hundreds of rupees."""
    x = Fraction(amount_paisa) * per_100 / 10_000
    return x.numerator // x.denominator


def load(path: Path) -> list[dict]:
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    out = []
    for n, e in rows:
        kind = at_row(n, entry_kind, e["Entry"])
        amount = at_row(n, money, e["Amount"], "Amount") if kind == PURCHASE else 0
        out.append({"row": n, "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf),
                    "name": at_row(n, text, e["Customer"], "Customer"), "kind": kind, "amount": amount,
                    "points": at_row(n, points, e["Points"], allow_zero=kind == PURCHASE), "note": e["Note"]})
    out.sort(key=lambda x: (x["date"], x["row"]))
    return out


def tally(entries: list[dict]) -> dict:
    t = {"spent": 0, "earned": 0, "bonus": 0, "redeemed": 0, "visits": 0, "last": None, "running": []}
    for e in entries:
        if e["kind"] == PURCHASE:
            t["spent"] += e["amount"]
            t["earned"] += e["points"]
            t["visits"] += 1
            t["last"] = e["date"]
        elif e["kind"] == BONUS:
            t["bonus"] += e["points"]
        else:
            t["redeemed"] += e["points"]
        t["running"].append(t["earned"] + t["bonus"] - t["redeemed"])
        if t["running"][-1] < 0:
            fail(f"Row {e['row']} of the book: {e['name']} redeems more points than they had then.")
    t["balance"] = t["earned"] + t["bonus"] - t["redeemed"]
    return t


def grouped(entries: list[dict]):
    groups: dict[str, list] = {}
    names: dict[str, str] = {}
    for e in entries:
        groups.setdefault(key(e["name"]), []).append(e)
        names.setdefault(key(e["name"]), e["name"])
    return groups, names


def worth(pts: int, value: int) -> str:
    return rs(pts * value)


def new_entry(v: dict, today: date, action: str, entries: list[dict]) -> dict:
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    who = text(v.get("customer"), "Customer")
    groups, names = grouped(entries)
    who = names.get(key(who), who)
    note = text(v.get("note"), "Note", required=False)
    if action == BUY:
        amount = money(v.get("amount"), "Purchase amount")
        pts = earned(amount, rule(v.get("rate")))
        return {"Date": show_date(d), "Customer": who, "Entry": PURCHASE, "Amount": plain(amount), "Points": str(pts),
                "Note": note}
    pts = points(v.get("points"), "Points to redeem" if action == USE else "Bonus points")
    if action == USE:
        have = tally(groups.get(key(who), []))["balance"]
        if pts > have:
            fail(f"{who} has only {have} points, so {pts} cannot be redeemed.")
    return {"Date": show_date(d), "Customer": who, "Entry": REDEEM if action == USE else BONUS, "Amount": "",
            "Points": str(pts), "Note": note}


def statement(entries, who, value) -> Result:
    groups, names = grouped(entries)
    k = find_name(who, names, "customer")
    t = tally(groups[k])
    rows = [[show_date(e["date"]), e["kind"], rs(e["amount"]) if e["kind"] == PURCHASE else "",
             f"+{e['points']}" if e["kind"] != REDEEM else f"-{e['points']}", bal, e["note"]]
            for e, bal in zip(groups[k], t["running"])]
    return Result(items=[(names[k], f"{t['balance']} points (worth {worth(t['balance'], value)})"),
                         ("Spent", f"{rs(t['spent'])} in {t['visits']} purchase(s)"),
                         ("Earned", f"{t['earned']} + {t['bonus']} bonus"), ("Redeemed", str(t["redeemed"]))],
                  columns=["Date", "Entry", "Amount", "Points", "Balance", "Note"], rows=rows)


def summary(entries, value) -> Result:
    groups, names = grouped(entries)
    table = []
    for k, es in groups.items():
        t = tally(es)
        table.append((t, k))
    table.sort(key=lambda tk: (-tk[0]["balance"], -tk[0]["spent"], tk[1]))
    outstanding = sum(t["balance"] for t, _ in table)
    top_t, top_k = max(table, key=lambda tk: (tk[0]["spent"], tk[1]))
    rows = [[names[k], t["visits"], rs(t["spent"]), t["earned"] + t["bonus"], t["redeemed"], t["balance"],
             worth(t["balance"], value), show_date(t["last"]) if t["last"] else ""] for t, k in table]
    return Result(items=[("Points held by customers", str(outstanding)),
                         ("Worth in discounts", worth(outstanding, value)),
                         ("Customers", str(len(table))),
                         ("Top spender", f"{names[top_k]}: {rs(top_t['spent'])}")],
                  columns=["Customer", "Purchases", "Spent", "Points earned", "Redeemed", "Balance", "Worth",
                           "Last purchase"], rows=rows)


def run(v: dict, today: date) -> Result:
    action = v.get("action") or SHOW
    if action not in (SHOW, BUY, USE, GIVE):
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != BUY)
    value = money(v.get("value"), "Value of 1 point", allow_zero=True)
    rule(v.get("rate"))
    added = ""
    if action != SHOW:
        row = new_entry(v, today, action, load(path))
        # a back-dated redemption must not leave anyone below zero points at an earlier date
        n = add_checked(path, COLUMNS, row, lambda p: [tally(es) for es in grouped(load(p))[0].values()])
        if row["Entry"] == PURCHASE:
            added = f"Added to row {n}: {row['Customer']} earns {row['Points']} points on {rs(money(row['Amount'], 'Amount'))}. "
        else:
            added = f"Added to row {n}: {row['Customer']}, {row['Entry'].lower()} {row['Points']} points. "
    entries = load(path)
    if not entries:
        fail(f"The book {path.name} has no entries yet.")
    who = clean(v.get("customer"))
    res = statement(entries, who, value) if who else summary(entries, value)
    res.note = added + "Points already in the book keep the rule they were earned under."
    return res
