"""Bank Reconciliation Helper core: match a bank statement to the bank column of the cash book.

Both are CSV files (saved from the bank's download or from Excel) whose first row names the columns. Each
row is money in or money out:
  bank statement  Credit / Deposit = money in, Debit / Withdrawal = money out (or one signed Amount column)
  cash book       Receipt (or Debit, the book's Dr side) = money in, Payment (or Credit) = money out
A book entry matches a bank entry with the same direction and the same amount (to the paisa) whose dates are
at most N days apart (cheques take days to clear); when both rows give a cheque number the numbers must
agree. Among several candidates the one with the same cheque number, then the nearest date, is used, and
each bank row is used once. What is left is the reconciliation:
  bank balance + deposits not yet credited - cheques not yet presented = adjusted bank balance
  book balance + bank credits not in the book - bank debits not in the book = adjusted book balance
The two adjusted balances agree when everything is explained. Balances come from the boxes, or else from
the last row of each file's Balance column (a Dr balance in the bank, or a Cr balance in the book, is an
overdraft and counts as negative).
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

MAX_ROWS = 100_000
MAX_DAYS = 90
VIEWS = ["Items to reconcile", "Matched pairs"]
DATE_COLS = ["date", "transaction date", "txn date", "value date", "posting date", "voucher date", "entry date",
             "book date", "cheque date"]
DESC_COLS = ["description", "narration", "particulars", "details", "transaction details", "remarks", "memo",
             "payee", "name", "account"]
CHQ_COLS = ["cheque no", "chq no", "cheque", "chq", "cheque number", "instrument no", "instrument", "ref no",
            "reference", "reference no", "check no"]
BAL_COLS = ["balance", "running balance", "closing balance", "available balance"]
AMT_COLS = ["amount", "net amount", "value"]
BANK_IN = ["credit", "credits", "deposit", "deposits", "money in", "paid in", "cr", "credit amount"]
BANK_OUT = ["debit", "debits", "withdrawal", "withdrawals", "money out", "paid out", "dr", "debit amount"]
BOOK_IN = ["receipt", "receipts", "debit", "dr", "deposit", "deposits", "money in", "in", "bank dr"]
BOOK_OUT = ["payment", "payments", "credit", "cr", "withdrawal", "withdrawals", "money out", "out", "bank cr"]


def find_col(header: list[str], names: list[str]) -> int | None:
    for n in names:
        if n in header:
            return header.index(n)
    return None


def file_path(value, label: str) -> Path:
    t = clean(value).strip('"')
    if not t:
        fail(f"Choose the {label} (a .csv file).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".xlsm", ".ods"):
        fail(f"{p.name} is an Excel file. In Excel use Save As, CSV, then choose the CSV.")
    if p.suffix.lower() == ".pdf":
        fail(f"{p.name} is a PDF. Download the statement as CSV or Excel from the bank, or copy it into Excel.")
    if not p.is_file():
        fail(f"File not found: {p}")
    return p


def signed(value, label: str, minus_word: str) -> int:
    """'1,500', '-1,500', '(1,500)' or '1,500 Dr' -> signed paisa; minus_word ('dr' or 'cr') marks a negative."""
    t = clean(value)
    neg = False
    m = re.fullmatch(r"(.*?)\s*(dr|cr)\.?", t, flags=re.IGNORECASE)
    if m:
        t, neg = m[1], m[2].lower() == minus_word
    if t.startswith("(") and t.endswith(")"):
        t, neg = t[1:-1], not neg
    if t.startswith("-"):
        t, neg = t[1:], not neg
    p = money(t, label, allow_zero=True)
    return -p if neg else p


def read_side(path: Path, side: str) -> dict:
    """Rows of one file: [{row, date, dir (+1 in / -1 out), amount (paisa), desc, chq}] and its last balance."""
    raw, body, _ = _read_text(path)
    first = next((ln for ln in body.splitlines() if ln.strip()), "")
    rows = list(csv.reader(io.StringIO(body), delimiter=_delimiter(first)))
    h = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if h is None:
        fail(f"{path.name} is empty.")
    header = [key(c) for c in rows[h]]
    ins, outs = (BANK_IN, BANK_OUT) if side == "bank" else (BOOK_IN, BOOK_OUT)
    c = {"date": find_col(header, DATE_COLS), "desc": find_col(header, DESC_COLS), "chq": find_col(header, CHQ_COLS),
         "bal": find_col(header, BAL_COLS), "in": find_col(header, ins), "out": find_col(header, outs),
         "amt": find_col(header, AMT_COLS)}
    what = "bank statement" if side == "bank" else "cash book"
    if c["date"] is None:
        fail(f"{path.name} has no Date column. The first row of the {what} should name the columns.")
    if (c["in"] is None or c["out"] is None) and c["amt"] is None:
        cols = "Debit and Credit (or Withdrawal and Deposit)" if side == "bank" else "Receipt and Payment"
        fail(f"{path.name} needs {cols} columns, or one Amount column (+ money in, - money out).")
    body_rows = [(i + 1, r) for i, r in enumerate(rows) if i > h and any(x.strip() for x in r)]
    if len(body_rows) > MAX_ROWS:
        fail(f"{path.name} has more than {MAX_ROWS:,} rows, which is more than this app handles.")
    mf = month_first_file([(n, {"Date": r[c["date"]] if c["date"] < len(r) else ""}) for n, r in body_rows], "Date")
    minus = "dr" if side == "bank" else "cr"
    out, balances = [], []

    def cell(r, k):
        j = c[k]
        return clean(r[j]) if j is not None and j < len(r) else ""

    def at(n, fn, *a, **kw):
        try:
            return fn(*a, **kw)
        except InputError as e:
            fail(f"Row {n} of {path.name}: {e}")
    for n, r in body_rows:
        if cell(r, "bal"):
            balances.append((n, at(n, signed, cell(r, "bal"), "Balance", minus)))
        if c["in"] is not None and c["out"] is not None:
            a_in = at(n, money, cell(r, "in"), "Money in", allow_zero=True, required=False)
            a_out = at(n, money, cell(r, "out"), "Money out", allow_zero=True, required=False)
            if a_in and a_out:
                fail(f"Row {n} of {path.name} has money both in and out. Put them on separate rows.")
            amt, d = (a_in, 1) if a_in else (a_out, -1)
        else:
            s = at(n, signed, cell(r, "amt"), "Amount", "dr" if side == "bank" else "cr") if cell(r, "amt") else 0
            amt, d = abs(s), (1 if s > 0 else -1)
        if not amt:
            continue   # an opening-balance or heading line
        day = at(n, parse_date, cell(r, "date"), "Date", month_first=mf)
        chq = re.sub(r"\D", "", cell(r, "chq")).lstrip("0")
        out.append({"row": n, "date": day, "dir": d, "amount": amt, "desc": cell(r, "desc")[:80], "chq": chq})
    # The closing balance is on the newest row. Many downloads list the oldest first (the last Balance is the
    # newest), but some list the newest first: then the FIRST Balance is the closing one, not the last.
    newest_first = len(out) > 1 and out[0]["date"] > out[-1]["date"]
    row, balance = (balances[0] if newest_first else balances[-1]) if balances else (None, None)
    return {"rows": out, "balance": balance, "balance_row": row, "newest_first": newest_first,
            "has_balance": c["bal"] is not None}


def match(book: list[dict], bank: list[dict], days: int) -> list[tuple[dict, dict]]:
    pairs, used = [], set()
    by_amount: dict[tuple, list[dict]] = {}
    for b in bank:
        by_amount.setdefault((b["dir"], b["amount"]), []).append(b)
    for e in sorted(book, key=lambda x: (x["date"], x["row"])):
        best = None
        for b in by_amount.get((e["dir"], e["amount"]), []):
            if b["row"] in used or abs((b["date"] - e["date"]).days) > days:
                continue
            if e["chq"] and b["chq"] and e["chq"] != b["chq"]:
                continue
            rank = (0 if e["chq"] and e["chq"] == b["chq"] else 1, abs((b["date"] - e["date"]).days), b["row"])
            if best is None or rank < best[0]:
                best = (rank, b)
        if best:
            used.add(best[1]["row"])
            pairs.append((e, best[1]))
    return pairs


def balance_input(value, label: str, from_file, has_col: bool, fname: str, minus: str) -> int:
    if clean(value):
        return signed(value, label, minus)
    if from_file is not None:
        return from_file
    fail(f"Enter the {label.lower()}" + (f" ({fname} has no Balance column to take it from)." if not has_col else "."))


def run(v: dict) -> Result:
    bank_p = file_path(v.get("bank"), "bank statement")
    book_p = file_path(v.get("book"), "cash book")
    if bank_p.resolve() == book_p.resolve():
        fail("Choose two different files: the bank's statement and your own cash book.")
    days = int(number(clean(v.get("days")) or "7", "Days apart", minimum=0, maximum=MAX_DAYS, integer=True))
    view = clean(v.get("view")) or VIEWS[0]
    if view not in VIEWS:
        fail("Choose what to show.")
    bank, book = read_side(bank_p, "bank"), read_side(book_p, "book")
    if not bank["rows"] or not book["rows"]:
        fail(f"{(bank_p if not bank['rows'] else book_p).name} has no entries with an amount.")
    bank_bal = balance_input(v.get("bank_balance"), "Balance as per bank statement", bank["balance"],
                             bank["has_balance"], bank_p.name, "dr")
    book_bal = balance_input(v.get("book_balance"), "Balance as per cash book", book["balance"],
                             book["has_balance"], book_p.name, "cr")
    pairs = match(book["rows"], bank["rows"], days)
    m_book = {e["row"] for e, _ in pairs}
    m_bank = {b["row"] for _, b in pairs}
    left_book = [e for e in book["rows"] if e["row"] not in m_book]
    left_bank = [b for b in bank["rows"] if b["row"] not in m_bank]
    transit = sum(e["amount"] for e in left_book if e["dir"] > 0)
    unpresented = sum(e["amount"] for e in left_book if e["dir"] < 0)
    bank_cr = sum(b["amount"] for b in left_bank if b["dir"] > 0)
    bank_dr = sum(b["amount"] for b in left_bank if b["dir"] < 0)
    adj_bank = bank_bal + transit - unpresented
    adj_book = book_bal + bank_cr - bank_dr
    diff = adj_bank - adj_book
    items = [("Result", "Reconciled: the adjusted balances agree" if diff == 0
              else f"Not reconciled: {rs(abs(diff))} is not explained"),
             ("Balance as per bank statement", rs(bank_bal)),
             ("+ Deposits not yet credited by the bank", rs(transit)),
             ("- Cheques issued not yet presented", rs(unpresented)),
             ("= Adjusted bank balance", rs(adj_bank)),
             ("Balance as per cash book", rs(book_bal)),
             ("+ Bank credits not in the book (direct deposits, profit)", rs(bank_cr)),
             ("- Bank debits not in the book (charges, tax, direct debits)", rs(bank_dr)),
             ("= Adjusted book balance", rs(adj_book)),
             ("Matched", f"{len(pairs)} of {len(book['rows'])} book entries and {len(bank['rows'])} bank entries")]

    def hint(x: dict, other: list[dict], where: str) -> str:
        same = [o for o in other if o["dir"] == x["dir"] and o["amount"] == x["amount"]]
        if same:
            o = min(same, key=lambda o: abs((o["date"] - x["date"]).days))
            return f"Same amount in the {where} on {show_date(o['date'])}"
        return ""
    if view == VIEWS[0]:
        rows = []
        for e in sorted(left_book, key=lambda x: (x["date"], x["row"])):
            rows.append(["Deposit not yet credited" if e["dir"] > 0 else "Cheque not yet presented", "Cash book",
                         e["row"], show_date(e["date"]), e["desc"], e["chq"], rs(e["amount"]), hint(e, left_bank, "bank")])
        for b in sorted(left_bank, key=lambda x: (x["date"], x["row"])):
            rows.append(["Bank credit, enter in the book" if b["dir"] > 0 else "Bank debit, enter in the book",
                         "Bank statement", b["row"], show_date(b["date"]), b["desc"], b["chq"], rs(b["amount"]),
                         hint(b, left_book, "book")])
        cols = ["Item", "Found in", "Row", "Date", "Description", "Cheque no", "Amount", "Hint"]
        note = (f"Entries were matched by amount within {days} day{'s' if days != 1 else ''}. "
                "A hint means the same amount is on the other side further apart: check it, or allow more days.")
    else:
        rows = [[show_date(e["date"]), e["desc"], show_date(b["date"]), b["desc"], e["chq"] or b["chq"],
                 ("In " if e["dir"] > 0 else "Out ") + rs(e["amount"]), (b["date"] - e["date"]).days]
                for e, b in sorted(pairs, key=lambda p: (p[0]["date"], p[0]["row"]))]
        cols = ["Book date", "Book description", "Bank date", "Bank description", "Cheque no", "Amount", "Days to clear"]
        note = "Each bank entry is matched to one book entry at most."
    taken = [f"the {what} balance is from row {side['balance_row']} of {p.name}"
             + (" (the file lists the newest entries first)" if side["newest_first"] else "")
             for what, side, p, typed in (("bank", bank, bank_p, v.get("bank_balance")),
                                          ("book", book, book_p, v.get("book_balance")))
             if not clean(typed) and side["balance_row"] is not None]
    if taken:
        note += " As typed balances were empty, " + " and ".join(taken) + "."
    return Result(items=items, columns=cols, rows=rows,
                  note=note + " Both files should cover the same period, ending on the statement date.")
