"""Gym Member Manager core: members, the fees they pay and when their membership runs out.

The book is a CSV file (Date, Member, Phone, Months, Fee, Note), one row for each fee paid (joining or
renewal), that the app adds rows to and that can also be opened in Excel. Each payment buys whole calendar
months. A payment made while the membership is still running adds the months after the current end
(paying early never loses days); a payment after it has run out starts on the day paid.
A membership starting on day D runs to day D-1 of the month N months later: 16 Dec + 1 month runs to
15 Jan; 1 Mar + 1 month to 31 Mar. When that month is too short, it runs to the month's last day
(31 Jan + 1 month to 28 Feb). Amounts are kept in whole paisa so totals never drift.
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
import calendar
from datetime import timedelta

from smallapps_win.spec import Result

COLUMNS = ["Date", "Member", "Phone", "Months", "Fee", "Note"]
LIST, ADD, MEMBER = "Members list", "Add a fee payment", "One member's history"
ACTIONS = [LIST, ADD, MEMBER]
ALL, SOON, ACTIVE = "All members", "Expiring soon or expired", "Active only"
SHOWS = [ALL, SOON, ACTIVE]
MAX_MONTHS = 36
MAX_FEE = 10_000_000  # rupees for one payment


def phone(value, label: str = "Phone", required: bool = False) -> str:
    """'0300-1234567', '+92 300 1234567' or a landline; 7 to 15 digits. Kept as typed (tidied)."""
    t = clean(value)
    if not t:
        if required:
            fail(f"Enter the {label.lower()}.")
        return ""
    digits = re.sub(r"[\s\-().]", "", t)
    if not re.fullmatch(r"\+?\d{7,15}", digits):
        fail(f"{label} \"{t}\" is not a phone number. Write it like 0300-1234567.")
    return t


def phone_key(value) -> str:
    """0300-1234567, +92 300 1234567 and 923001234567 are the same mobile number."""
    d = re.sub(r"\D", "", clean(value))
    if d.startswith("92") and len(d) == 12:
        d = "0" + d[2:]
    return d


def months(value, label: str = "Months") -> int:
    return int(number(clean(value), label, minimum=1, maximum=MAX_MONTHS, integer=True))


def last_day(start: date, n: int) -> date:
    """The last day of n calendar months that start on `start`."""
    y, m = divmod(start.month - 1 + n, 12)
    y, m = start.year + y, m + 1
    days_in = calendar.monthrange(y, m)[1]
    if start.day > days_in:
        return date(y, m, days_in)
    return date(y, m, start.day) - timedelta(days=1)


def fee(value) -> int:
    p = money(value, "Fee", allow_zero=True)
    if p > MAX_FEE * 100:
        fail(f"Fee must be at most Rs {MAX_FEE:,}.")
    return p


def load(path: Path) -> list[dict]:
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    out = [{"row": n, "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf),
            "name": at_row(n, text, e["Member"], "Member"), "phone": at_row(n, phone, e["Phone"]),
            "months": at_row(n, months, e["Months"]), "fee": at_row(n, fee, e["Fee"]), "note": e["Note"]}
           for n, e in rows]
    out.sort(key=lambda x: (x["date"], x["row"]))
    return out


def membership(payments: list[dict]) -> dict:
    """Replay one member's payments (in date order): each period and the final end date."""
    till = None
    periods = []
    for p in payments:
        start = p["date"] if till is None or p["date"] > till else till + timedelta(days=1)
        till = last_day(start, p["months"])
        periods.append((start, till))
    return {"till": till, "periods": periods, "paid": sum(p["fee"] for p in payments),
            "phone": next((p["phone"] for p in reversed(payments) if p["phone"]), ""),
            "first": payments[0]["date"], "last": payments[-1]["date"]}


def status(till: date, today: date) -> tuple[int, str]:
    left = (till - today).days
    if left > 0:
        return left, f"Active, {left} day{'s' if left != 1 else ''} left"
    if left == 0:
        return 0, "Last day today"
    return left, f"Expired {-left} day{'s' if left != -1 else ''} ago"


def grouped(entries: list[dict]) -> tuple[dict, dict]:
    groups: dict[str, list] = {}
    names: dict[str, str] = {}
    for e in entries:
        k = key(e["name"])
        groups.setdefault(k, []).append(e)
        names.setdefault(k, e["name"])
    return groups, names


def members_list(entries: list[dict], today: date, v: dict) -> Result:
    show = v.get("show") or ALL
    if show not in SHOWS:
        fail("Choose which members to show.")
    soon_t = clean(v.get("soon_days"))
    soon = int(number(soon_t, "Expiring within (days)", minimum=0, maximum=365, integer=True)) if soon_t else 7
    start, end = date_range(v.get("start"), v.get("end"))
    groups, names = grouped(entries)
    table, active, expiring, expired = [], 0, 0, 0
    for k, ps in groups.items():
        m = membership(ps)
        left, words = status(m["till"], today)
        active += left >= 0
        expired += left < 0
        expiring += 0 <= left <= soon
        if show == ACTIVE and left < 0 or show == SOON and left > soon:
            continue
        table.append((left, key(names[k]), [names[k], m["phone"], show_date(m["till"]), words, rs(m["paid"]),
                                            show_date(m["last"])]))
    table.sort(key=lambda t: (t[0], t[1]))
    collected = sum(e["fee"] for e in entries if in_range(e["date"], start, end))
    period = ("from " + show_date(start) if start else "") + (" to " + show_date(end) if end else "")
    return Result(items=[("Active members", f"{active} of {len(groups)}"),
                         (f"Expiring within {soon} days", str(expiring)), ("Expired", str(expired)),
                         ("Fees collected" + (f" ({period.strip()})" if period else ""), rs(collected))],
                  columns=["Member", "Phone", "Valid till", "Status", "Total paid", "Last payment"],
                  rows=[t[2] for t in table], note="Soonest to expire first. Choose a member to see every payment.")


def history(entries: list[dict], who: str, today: date) -> Result:
    groups, names = grouped(entries)
    k = find_name(who, names, "member")
    ps = groups[k]
    m = membership(ps)
    _, words = status(m["till"], today)
    rows = [[show_date(p["date"]), p["months"], rs(p["fee"]), show_date(a), show_date(b), p["note"]]
            for p, (a, b) in zip(ps, m["periods"])]
    return Result(items=[(names[k], f"{words} (valid till {show_date(m['till'])})"), ("Phone", m["phone"] or "not given"),
                         ("Member since", show_date(m["first"])), ("Total paid", rs(m["paid"])),
                         ("Months paid", str(sum(p["months"] for p in ps)))],
                  columns=["Paid on", "Months", "Fee", "From", "Till", "Note"], rows=rows)


def add(path: Path, entries: list[dict], v: dict, today: date) -> tuple[str, str]:
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    who = text(v.get("member"), "Member name")
    ph = phone(v.get("phone"))
    groups, names = grouped(entries)
    who = names.get(key(who), who)  # an existing member typed in another case keeps the book's spelling
    if ph:  # the same phone under another name is almost always a typing slip
        for k, ps in groups.items():
            known = membership(ps)["phone"]
            if known and phone_key(known) == phone_key(ph) and k != key(who):
                fail(f"{ph} is already the phone of {names[k]}. Use that name, or check the number.")
    if key(who) not in groups and not ph:
        close = difflib.get_close_matches(key(who), list(names), n=1, cutoff=0.85)
        if close:
            fail(f"{who} is a new member, but {names[close[0]]} is already in the book. Use that name, or add a "
                 "phone number to show this is someone new.")
    row = {"Date": show_date(d), "Member": who, "Phone": ph, "Months": str(months(v.get("months"))),
           "Fee": plain(fee(v.get("fee"))), "Note": text(v.get("note"), "Note", required=False)}
    n = add_checked(path, COLUMNS, row, load)
    return who, f"Added to row {n}: {row['Date']}, {who}, {row['Months']} month(s), {rs(fee(row['Fee']))}. "


def run(v: dict, today: date) -> Result:
    action = v.get("action") or LIST
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != ADD)
    entries = load(path)
    added = ""
    if action == ADD:
        who, added = add(path, entries, v, today)
        res = history(load(path), who, today)
    else:
        if not entries:
            fail(f"The book {path.name} has no members yet.")
        who = clean(v.get("member"))
        if action == MEMBER and not who:
            fail("Type the member's name to see their history.")
        res = history(entries, who, today) if action == MEMBER else members_list(entries, today, v)
    res.note = added + (res.note or f"The book is {path}; it can also be opened in Excel.")
    return res
