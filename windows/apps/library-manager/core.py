"""Library Manager core: books issued and returned, for a school, office or community library.

The library book is a CSV file (Date, Entry, Book, Borrower, Due date, Fine, Note) that the app adds rows to
and that can also be opened in Excel. Each copy is named by its code or title (give copies of the same title
their own codes, such as "Urdu Reader 5 #2"). Entries are read in date order (rows of the same day in file
order):
  Issued    the book goes to the borrower until the due date (date + loan days, written into the row)
  Renewed   the same borrower keeps it; the new due date is written into the row
  Returned  the book is back; days late = return date - due date (never below 0), and the fine charged =
            days late x the fine per day in force at the time, written into the row
So changing the loan days or the fine later never changes old entries. A book cannot be issued while it is
out, and a book that is not out cannot be returned.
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
from datetime import timedelta

from smallapps_win.spec import Result

COLUMNS = ["Date", "Entry", "Book", "Borrower", "Due date", "Fine", "Note"]
ISSUED, RENEWED, RETURNED = "Issued", "Renewed", "Returned"
OUT, ISSUE, RETURN, RENEW, HISTORY = ("Books out (overdue first)", "Issue a book", "Return a book", "Renew a book",
                                      "History of a book or borrower")
ACTIONS = [OUT, ISSUE, RETURN, RENEW, HISTORY]
_WORDS = {ISSUED: {"issued", "issue", "lent", "out"}, RENEWED: {"renewed", "renew"},
          RETURNED: {"returned", "return", "back", "in"}}
MAX_LOAN_DAYS = 365
MAX_FINE_PER_DAY = 10_000  # rupees


def entry_kind(value) -> str:
    k = key(value)
    for kind, words in _WORDS.items():
        if k in words:
            return kind
    fail(f"Entry \"{clean(value)}\" should be Issued, Renewed or Returned.")


def load(path: Path) -> list[dict]:
    """Every row, checked, in date order, with the library replayed: a problem names its row."""
    rows = read_book(path, COLUMNS)
    mf = month_first_file(rows, "Date") or month_first_file(rows, "Due date")
    out = []
    for n, e in rows:
        kind = at_row(n, entry_kind, e["Entry"])
        x = {"row": n, "date": at_row(n, parse_date, e["Date"], "Date", month_first=mf), "kind": kind,
             "book": at_row(n, text, e["Book"], "Book"),
             "borrower": at_row(n, text, e["Borrower"], "Borrower", required=kind != RETURNED),
             "due": at_row(n, parse_date, e["Due date"], "Due date", month_first=mf) if kind != RETURNED else None,
             "fine": at_row(n, money, e["Fine"], "Fine", allow_zero=True, required=False) if kind == RETURNED else 0,
             "note": e["Note"]}
        if x["due"] and x["due"] < x["date"]:
            fail(f"Row {n} of the book: the due date {show_date(x['due'])} is before {show_date(x['date'])}.")
        out.append(x)
    out.sort(key=lambda x: (x["date"], x["row"]))
    replay(out)
    return out


def replay(entries: list[dict]) -> dict[str, dict]:
    """{book key: the issue (or renewal) entry} for every book out after all entries."""
    out: dict[str, dict] = {}
    for e in entries:
        k = key(e["book"])
        cur = out.get(k)
        if e["kind"] == ISSUED:
            if cur:
                fail(f"Row {e['row']} of the book: {e['book']} is issued again, but it is still out with "
                     f"{cur['borrower']} (issued {show_date(cur['issued'])}).")
            out[k] = {**e, "issued": e["date"]}
        else:
            if not cur:
                fail(f"Row {e['row']} of the book: {e['book']} is {e['kind'].lower()}, but it is not out.")
            if e["borrower"] and key(e["borrower"]) != key(cur["borrower"]):
                fail(f"Row {e['row']} of the book: {e['book']} is out with {cur['borrower']}, not {e['borrower']}.")
            if e["kind"] == RENEWED:
                out[k] = {**e, "issued": cur["issued"], "borrower": cur["borrower"]}
            else:
                e["borrower"] = cur["borrower"]
                e["issued"], e["was_due"] = cur["issued"], cur["due"]
                del out[k]
    return out


def late_days(due: date, d: date) -> int:
    return max(0, (d - due).days)


def settings(v: dict) -> tuple[int, int]:
    loan = int(number(clean(v.get("loan_days")) or "14", "Loan days", minimum=1, maximum=MAX_LOAN_DAYS, integer=True))
    fine = money(clean(v.get("fine")) or "0", "Fine per day late (Rs)", allow_zero=True)
    if fine > MAX_FINE_PER_DAY * 100:
        fail(f"Fine per day late (Rs) must be at most {MAX_FINE_PER_DAY:,}.")
    return loan, fine


def books_out(entries: list[dict], today: date, fine: int) -> Result:
    out = replay(entries)
    if not out:
        return Result(items=[("Books out", "0"), ("Overdue", "0"), ("Entries in the book", str(len(entries)))],
                      note="Every book is in.")
    rows, overdue, fines, soon = [], 0, 0, 0
    for e in out.values():
        late = late_days(e["due"], today)
        overdue += late > 0
        soon += 0 <= (e["due"] - today).days <= 3
        fines += late * fine
        rows.append((-late, e["due"], key(e["book"]), [e["book"], e["borrower"], show_date(e["issued"]),
                                                       show_date(e["due"]), late or "", rs(late * fine) if late and fine else ""]))
    rows.sort(key=lambda r: r[:3])
    return Result(items=[("Books out", str(len(out))), ("Overdue", str(overdue)), ("Due in the next 3 days", str(soon)),
                         ("Fines if returned today", rs(fines)), ("Entries in the book", str(len(entries)))],
                  columns=["Book", "Borrower", "Issued", "Due", "Days late", "Fine so far"], rows=[r[3] for r in rows],
                  note="Most overdue first." + ("" if fine else " Enter a fine per day to see fines."))


def history(entries: list[dict], who: str, today: date, fine: int) -> Result:
    """Every entry for one book or one borrower (whichever the text names)."""
    replay(entries)  # fills in borrower, issued and was_due on Returned rows
    books = {key(e["book"]): e["book"] for e in entries}
    people = {key(e["borrower"]): e["borrower"] for e in entries if e["borrower"]}
    k = key(who)
    if k in books:
        mine = [e for e in entries if key(e["book"]) == k]
        title = books[k]
    elif k in people:
        mine = [e for e in entries if key(e["borrower"]) == k]
        title = people[k]
    else:
        find_name(who, {**books, **people}, "book or borrower")
    rows = []
    for e in mine:
        due = e["due"] or e.get("was_due")
        late = late_days(e["was_due"], e["date"]) if e["kind"] == RETURNED else ""
        rows.append([show_date(e["date"]), e["kind"], e["book"], e["borrower"], show_date(due) if due else "",
                     late or "", rs(e["fine"]) if e["fine"] else "", e["note"]])
    still = replay(entries)
    now_out = [x for x in still.values() if key(x["book"]) == k or key(x["borrower"]) == k]
    status = "; ".join(f"{x['book']} with {x['borrower']}, due {show_date(x['due'])}"
                       + (f" ({late_days(x['due'], today)} day(s) late)" if late_days(x['due'], today) else "")
                       for x in now_out) or "nothing out"
    return Result(items=[(title, status), ("Times issued", str(sum(e["kind"] == ISSUED for e in mine))),
                         ("Returned late", str(sum(1 for r in rows if r[1] == RETURNED and r[5]))),
                         ("Fines charged", rs(sum(e["fine"] for e in mine)))],
                  columns=["Date", "Entry", "Book", "Borrower", "Due", "Days late", "Fine", "Note"], rows=rows)


def add(path: Path, entries: list[dict], v: dict, action: str, today: date, loan: int, fine: int) -> str:
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"The date {show_date(d)} is in the future.")
    out = replay(entries)
    book = text(v.get("book"), "Book")
    k = key(book)
    note = text(v.get("note"), "Note", required=False)
    if action == ISSUE:
        who = text(v.get("borrower"), "Borrower")
        # the same borrower typed in another case keeps the spelling already in the book
        who = next((e["borrower"] for e in entries if e["borrower"] and key(e["borrower"]) == key(who)), who)
        if k in out:
            cur = out[k]
            fail(f"{cur['book']} is already out with {cur['borrower']} (due {show_date(cur['due'])}). "
                 "Return it first, or give this copy its own code.")
        cap = clean(v.get("max_books"))
        if cap:
            most = int(number(cap, "Most books one borrower may have", minimum=1, maximum=100, integer=True))
            has = [x["book"] for x in out.values() if key(x["borrower"]) == key(who)]
            if len(has) >= most:
                fail(f"{who} already has {len(has)} book(s) out ({', '.join(has)}); the limit is {most}.")
        due = d + timedelta(days=loan)
        row = {"Date": show_date(d), "Entry": ISSUED, "Book": book, "Borrower": who, "Due date": show_date(due),
               "Note": note}
        msg = f"{book} issued to {who}, due back {show_date(due)} ({loan} days)."
    else:
        if k not in out:
            hint = {key(x["book"]): x["book"] for x in out.values()}
            find_name(book, hint, "book out")
        cur = out[k]
        if d < cur["date"]:
            fail(f"{cur['book']} was {cur['kind'].lower()} on {show_date(cur['date'])}, after {show_date(d)}.")
        who = clean(v.get("borrower"))
        if who and key(who) != key(cur["borrower"]):
            fail(f"{cur['book']} is out with {cur['borrower']}, not {who}.")
        if action == RENEW:
            late = late_days(cur["due"], d)
            if late:
                fail(f"{cur['book']} is {late} day(s) overdue. Return it first (so any fine is charged), "
                     "then issue it again.")
            due = d + timedelta(days=loan)
            row = {"Date": show_date(d), "Entry": RENEWED, "Book": cur["book"], "Borrower": cur["borrower"],
                   "Due date": show_date(due), "Note": note}
            msg = f"{cur['book']} renewed for {cur['borrower']}, now due {show_date(due)}."
        else:
            late = late_days(cur["due"], d)
            charge = late * fine
            row = {"Date": show_date(d), "Entry": RETURNED, "Book": cur["book"], "Borrower": cur["borrower"],
                   "Fine": plain(charge) if charge else "", "Note": note}
            msg = (f"{cur['book']} returned by {cur['borrower']}, "
                   + (f"{late} day(s) late: fine {rs(charge)}." if late and fine else
                      f"{late} day(s) late." if late else "on time."))
    n = add_checked(path, COLUMNS, row, load)
    return f"Row {n}: {msg}"


def run(v: dict, today: date) -> Result:
    action = v.get("action") or OUT
    if action not in ACTIONS:
        fail("Choose what to do.")
    loan, fine = settings(v)
    path = book_path(v.get("book_file"), must_exist=action != ISSUE)
    entries = load(path)
    if action in (RETURN, RENEW) and not entries:
        fail(f"The library book {path.name} has no entries yet.")
    if action == HISTORY:
        who = clean(v.get("book")) or clean(v.get("borrower"))
        if not who:
            fail("Type a book or a borrower to see their history.")
        return history(entries, who, today, fine)
    if action == OUT:
        return books_out(entries, today, fine)
    msg = add(path, entries, v, action, today, loan, fine)
    res = books_out(load(path), today, fine)
    res.items.insert(0, ("Done", msg))
    return res
