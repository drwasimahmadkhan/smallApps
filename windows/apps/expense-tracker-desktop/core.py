"""Expense Tracker (desktop) core: personal expenses with month and year reports and a monthly budget.

The expense book is a CSV file (Date, Category, Amount, Paid by, Note) that the app adds rows to and that
can also be opened in Excel. Categories are matched without regard to capitals or extra spaces.
Month report: spending by category with its share of the month, the previous month for comparison and
the budget left. For the month still running, the previous month is counted only up to the same day,
so the comparison is fair, and the money left is spread over the days left (today included):
  per day = (budget - spent) / days left in the month.
Amounts are kept in whole paisa so totals never drift.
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

from smallapps_win.spec import Result

COLUMNS = ["Date", "Category", "Amount", "Paid by", "Note"]
PAID_BY = ["Cash", "Card", "JazzCash / Easypaisa", "Bank transfer", "Other"]
_PAID_WORDS = {"cash": "Cash", "card": "Card", "debit card": "Card", "credit card": "Card",
               "jazzcash / easypaisa": "JazzCash / Easypaisa", "jazzcash": "JazzCash / Easypaisa",
               "easypaisa": "JazzCash / Easypaisa", "mobile wallet": "JazzCash / Easypaisa",
               "bank transfer": "Bank transfer", "bank": "Bank transfer", "online": "Bank transfer", "other": "Other",
               "": "Cash"}
ADD, MONTH, YEAR, FIND = "Add an expense", "Month report", "Year by month", "Find expenses"
ACTIONS = [MONTH, ADD, YEAR, FIND]
MAX_EXPENSE = 100_000_000   # rupees in one entry
MAX_BUDGET_LINES = 50


def paid_by(value) -> str:
    k = key(value)
    if k in _PAID_WORDS:
        return _PAID_WORDS[k]
    fail(f"Paid by \"{clean(value)}\" should be one of: {', '.join(PAID_BY)}.")


def amount(value, label: str = "Amount") -> int:
    p = money(value, label)
    if p > MAX_EXPENSE * 100:
        fail(f"{label} must be at most Rs {MAX_EXPENSE:,}.")
    return p


def parse_month(value, label: str = "Month") -> tuple[int, int]:
    """'Dec-2026', 'December 2026', '12-2026' or '2026-12' -> (2026, 12)."""
    t = clean(value)
    m = re.fullmatch(r"([A-Za-z]{3,9})[-/., ]*(\d{2}|\d{4})", t)
    y = mo = None
    if m and m[1][:3].lower() in MONTHS and FULL_MONTHS[MONTHS.index(m[1][:3].lower())].startswith(m[1].lower()):
        mo, y = MONTHS.index(m[1][:3].lower()) + 1, int(m[2])
    elif m := re.fullmatch(r"(\d{1,2})[-/. ](\d{2}|\d{4})", t):
        mo, y = int(m[1]), int(m[2])
    elif m := re.fullmatch(r"(\d{4})[-/.](\d{1,2})", t):
        y, mo = int(m[1]), int(m[2])
    if y is not None and y < 100:
        y += 2000
    if mo is None or not 1 <= mo <= 12:
        fail(f"{label} \"{t}\" is not a month. Write it like Dec-2026.")
    if not 1990 <= y <= 2100:
        fail(f"{label} {t} is outside the years 1990 to 2100.")
    return y, mo


def show_month(ym: tuple[int, int]) -> str:
    return f"{MONTHS[ym[1] - 1].title()}-{ym[0]}"


def prev_month(ym: tuple[int, int]) -> tuple[int, int]:
    return (ym[0] - 1, 12) if ym[1] == 1 else (ym[0], ym[1] - 1)


def pct(part: int, whole: int) -> str:
    if not whole:
        return "-"
    return f"{(Decimal(part) * 100 / Decimal(whole)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)}%"


def budgets(value) -> tuple[int | None, dict[str, tuple[str, int]]]:
    """Lines like 'Total = 80,000' or 'Food: 25000' -> (total or None, {category key: (name, paisa)})."""
    total, per = None, {}
    lines = [ln for ln in str(value or "").splitlines() if clean(ln)]
    if len(lines) > MAX_BUDGET_LINES:
        fail(f"Give at most {MAX_BUDGET_LINES} budget lines.")
    for ln in lines:
        m = re.fullmatch(r"\s*(.+?)\s*[=:]\s*(.+?)\s*", ln)
        if not m:
            fail(f"Budget line \"{clean(ln)}\" should look like Food = 25000.")
        name = text(m[1], "Budget category")
        p = amount(m[2], f"Budget for {name}")
        if key(name) in ("total", "all", "month", "monthly"):
            total = p
        else:
            if key(name) in per:
                fail(f"{name} has two budget lines.")
            per[key(name)] = (name, p)
    if total is not None and per and sum(p for _, p in per.values()) > total:
        fail(f"The category budgets add up to {rs(sum(p for _, p in per.values()))}, more than the total budget "
             f"of {rs(total)}.")
    return total, per


def load(path: Path) -> list[dict]:
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date")
    out = [{"row": n, "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf),
            "cat": at_row(n, text, e["Category"], "Category", max_len=40), "amount": at_row(n, amount, e["Amount"]),
            "paid": at_row(n, paid_by, e["Paid by"]), "note": e["Note"]} for n, e in rows]
    out.sort(key=lambda x: (x["date"], x["row"]))
    return out


def names(entries: list[dict]) -> dict[str, str]:
    out: dict[str, str] = {}
    for e in entries:
        out.setdefault(key(e["cat"]), e["cat"])
    return out


def ym(d: date) -> tuple[int, int]:
    return d.year, d.month


def month_report(entries: list[dict], month: tuple[int, int], today: date, total_budget, per_budget) -> Result:
    days_in = calendar.monthrange(*month)[1]
    running = month == ym(today)
    if month > ym(today):
        fail(f"{show_month(month)} has not started yet.")
    cut = today.day if running else days_in
    last = prev_month(month)
    cats = names(entries)
    this = [e for e in entries if ym(e["date"]) == month]
    before = [e for e in entries if ym(e["date"]) == last and e["date"].day <= cut]
    spent = sum(e["amount"] for e in this)
    by_cat: dict[str, int] = {}
    for e in this:
        by_cat[key(e["cat"])] = by_cat.get(key(e["cat"]), 0) + e["amount"]
    prev_cat: dict[str, int] = {}
    for e in before:
        prev_cat[key(e["cat"])] = prev_cat.get(key(e["cat"]), 0) + e["amount"]
    shown = set(by_cat) | set(prev_cat) | set(per_budget)
    rows = []
    for k in shown:
        s, p = by_cat.get(k, 0), prev_cat.get(k, 0)
        b = per_budget.get(k)
        rows.append((-s, key(cats.get(k) or b[0]), [cats.get(k) or b[0], rs(s), pct(s, spent), rs(p),
                     (("+" if s > p else "-") + rs(abs(s - p))) if s != p else "same",
                     rs(b[1]) if b else "", (balance(b[1] - s)) if b else ""]))
    rows.sort(key=lambda r: (r[0], r[1]))
    prev_total = sum(e["amount"] for e in before)
    items = [(f"Spent in {show_month(month)}" + (f" (to {show_date(today)})" if running else ""), rs(spent)),
             (f"{show_month(last)}" + (f" to day {cut}" if running and cut < calendar.monthrange(*last)[1] else ""),
              rs(prev_total) + (f" ({'up' if spent > prev_total else 'down'} {pct(abs(spent - prev_total), prev_total)})"
                                if prev_total and spent != prev_total else ""))]
    days_counted = cut
    items.append(("Average a day", rs(round_div(spent, days_counted))))
    if total_budget is not None:
        left = total_budget - spent
        items.append(("Budget", f"{rs(total_budget)}: {balance(left)}"))
        if running:
            days_left = days_in - today.day + 1
            items.append(("Can spend a day for the rest of the month",
                          f"{rs(round_div(left, days_left))} for {days_left} day(s)" if left > 0 else "nothing (over budget)"))
    paid = {}
    for e in this:
        paid[e["paid"]] = paid.get(e["paid"], 0) + e["amount"]
    if paid:
        items.append(("Paid by", ", ".join(f"{p} {rs(a)}" for p, a in sorted(paid.items(), key=lambda x: -x[1]))))
    return Result(items=items, columns=["Category", "Spent", "Share", f"{show_month(last)}" + (f" (to day {cut})" if running else ""),
                                        "Change", "Budget", "Budget left"],
                  rows=[r[2] for r in rows],
                  note="Biggest spending first." + (" For the running month the previous month is counted only up to "
                                                    "the same day, so the change is fair." if running else ""))


def round_div(paisa: int, n: int) -> int:
    """paisa / n rounded half up (away from zero) to a whole paisa."""
    q = (Decimal(abs(paisa)) / Decimal(n)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(q) if paisa >= 0 else -int(q)


def balance(paisa: int) -> str:
    return f"{rs(paisa)} left" if paisa >= 0 else f"{rs(-paisa)} over"


def year_report(entries: list[dict], year: int, today: date, total_budget) -> Result:
    if year > today.year:
        fail(f"{year} has not started yet.")
    cats = names(entries)
    last_month = 12 if year < today.year else today.month
    rows, total, months = [], 0, []
    for m in range(1, last_month + 1):
        es = [e for e in entries if ym(e["date"]) == (year, m)]
        s = sum(e["amount"] for e in es)
        by: dict[str, int] = {}
        for e in es:
            by[key(e["cat"])] = by.get(key(e["cat"]), 0) + e["amount"]
        top = max(by.items(), key=lambda x: (x[1], x[0])) if by else None
        total += s
        months.append((s, m))
        rows.append([show_month((year, m)), rs(s), len(es), f"{cats[top[0]]} ({rs(top[1])})" if top else "",
                     balance(total_budget - s) if total_budget is not None else ""])
    first = next((m for s, m in months if s), None)
    if first is None:
        fail(f"There are no expenses in {year}.")
    counted = last_month - first + 1
    big = max(months, key=lambda x: (x[0], -x[1]))
    by_year: dict[str, int] = {}
    for e in entries:
        if e["date"].year == year:
            by_year[key(e["cat"])] = by_year.get(key(e["cat"]), 0) + e["amount"]
    top3 = sorted(by_year.items(), key=lambda x: (-x[1], x[0]))[:3]
    return Result(items=[(f"Spent in {year}", rs(total)),
                         ("Monthly average", f"{rs(round_div(total, counted))} over {counted} month(s)"),
                         ("Biggest month", f"{show_month((year, big[1]))} ({rs(big[0])})"),
                         ("Top categories", ", ".join(f"{cats[k]} {rs(a)} ({pct(a, total)})" for k, a in top3))],
                  columns=["Month", "Spent", "Entries", "Biggest category", "Against the budget"],
                  rows=rows[first - 1:],
                  note="The monthly average counts every month from the first month with an expense"
                       + (" to this month (which is still running)." if year == today.year else " to December."))


def find(entries: list[dict], words: str, month) -> Result:
    w = key(words)
    hits = [e for e in entries if (not w or w in key(e["cat"]) or w in key(e["note"]) or w == key(e["paid"]))
            and (month is None or ym(e["date"]) == month)]
    if not hits:
        fail("No expenses match." + (f" (Searched {show_month(month)} only.)" if month else ""))
    total = sum(e["amount"] for e in hits)
    return Result(items=[("Expenses found", str(len(hits))), ("Total", rs(total)),
                         ("From", f"{show_date(hits[0]['date'])} to {show_date(hits[-1]['date'])}")],
                  columns=["Date", "Category", "Amount", "Paid by", "Note", "Row"],
                  rows=[[show_date(e["date"]), e["cat"], rs(e["amount"]), e["paid"], e["note"], e["row"]] for e in hits],
                  note="Matches the category, the note or how it was paid. Row is the row in the book, to fix a "
                       "mistake in Excel.")


def add(path: Path, entries: list[dict], v: dict, today: date) -> str:
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    cat = text(v.get("category"), "Category", max_len=40)
    cats = names(entries)
    if key(cat) in cats:
        cat = cats[key(cat)]
    else:
        close = difflib.get_close_matches(key(cat), list(cats), n=1, cutoff=0.85)
        if close and "new category" not in key(v.get("note")):
            fail(f"{cat} is a new category, but {cats[close[0]]} is already in the book. Use that name, or write "
                 "\"new category\" in the note to start it anyway.")
    row = {"Date": show_date(d), "Category": cat, "Amount": plain(amount(v.get("amount"))),
           "Paid by": paid_by(v.get("paid_by")), "Note": text(v.get("note"), "Note", required=False)}
    n = add_checked(path, COLUMNS, row, load)
    return f"Row {n}: {rs(amount(row['Amount']))} on {cat}, {row['Date']}, {row['Paid by']}."


def run(v: dict, today: date) -> Result:
    action = v.get("action") or MONTH
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != ADD)
    total_budget, per_budget = budgets(v.get("budget"))
    mt = clean(v.get("month"))
    month = parse_month(mt) if mt else None
    entries = load(path)
    done = ""
    if action == ADD:
        done = add(path, entries, v, today)
        entries = load(path)
        action, month = MONTH, month or ym(optional_date(v.get("date"), "Date", today))
    if not entries:
        fail(f"The book {path.name} has no expenses yet.")
    if action == FIND:
        return find(entries, clean(v.get("find")), month)
    if action == YEAR:
        return year_report(entries, (month or ym(today))[0], today, total_budget)
    res = month_report(entries, month or ym(today), today, total_budget, per_budget)
    if done:
        res.items.insert(0, ("Done", done))
    res.note += f" The book is {path}; it can also be opened in Excel."
    return res
