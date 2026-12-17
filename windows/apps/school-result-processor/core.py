"""School Result Processor core: marks entered subject by subject into one marks book, then the class result.

The marks book is a CSV file (Exam, Class, Roll no, Name, Subject, Marks, Total) that the app adds rows to and
that can also be opened in Excel. Each teacher enters the marks of their own subject for a class, as lines of
"Roll | Name | Marks" (the name can be left out once the student is known); A or Abs means absent. A mark
entered again for the same student and subject replaces the old one only when asked to, and the last row
counts. The result of an exam and class is then worked out exactly:
- a student passes a subject at the pass percentage of that subject's total or more (33% of 75 = 24.75, so
  25 passes and 24 fails); absent counts as 0 and as failed; a student passes only when every subject is passed;
- percentage = marks obtained / total marks x 100, rounded half up to 2 decimals; the grade comes from the
  grade scale (an input, with the scale used by Pakistani boards as the example default; below the lowest = F);
- positions go by total marks with the standard competition ranking (equal totals share: 1, 2, 2, 4), and
  only students with every subject entered get one; the others are listed as incomplete with what is missing.
The subject analysis gives each subject's average, highest, lowest and pass rate.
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

COLUMNS = ["Exam", "Class", "Roll no", "Name", "Subject", "Marks", "Total"]
ENTER, RESULT, SUBJECTS, MISSING = ("Enter marks for a subject", "Class result", "Subject analysis",
                                    "Missing marks")
ACTIONS = [RESULT, ENTER, SUBJECTS, MISSING]
DEFAULT_SCALE = "A1 80, A 70, B 60, C 50, D 40, E 33"
ABSENT = {"a", "ab", "abs", "absent"}
MAX_TOTAL = 1000
MAX_STUDENTS = 1000


def frac(value, label: str, maximum: float) -> Fraction:
    s = clean(value)
    number(s, label, minimum=0, maximum=maximum)
    f = Fraction(s.replace(",", ""))
    if f * 100 != int(f * 100):
        fail(f"{label} can have at most 2 decimals.")
    return f


def parse_scale(value) -> list[tuple[str, Fraction]]:
    out = []
    for part in [p.strip() for p in re.split(r"[,;\n]", clean(value) or DEFAULT_SCALE) if p.strip()]:
        m = re.fullmatch(r"(\S{1,4})\s+(\d+(?:\.\d+)?)%?", part)
        if not m:
            fail(f"\"{part}\" in the grade scale should be a grade and its lowest percentage, like A 70.")
        out.append((m[1], frac(m[2], f"Grade {m[1]}", 100)))
    lows = [low for _, low in out]
    if lows != sorted(lows, reverse=True) or len(set(lows)) != len(lows):
        fail("List the grades from the highest to the lowest percentage, each with a different percentage.")
    return out


def pct(got: Fraction, out_of: Fraction) -> Decimal:
    """Percentage rounded half up to 2 decimals (76.3636... -> 76.36)."""
    x = Fraction(got) * 100 / out_of
    return (Decimal(x.numerator) / Decimal(x.denominator)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def grade(p: Decimal, scale) -> str:
    return next((g for g, low in scale if p >= Decimal(low.numerator) / Decimal(low.denominator)), "F")


def show(x: Fraction) -> str:
    return str(x.numerator) if x.denominator == 1 else f"{float(x):.2f}".rstrip("0").rstrip(".")


def roll(value, label: str = "Roll no") -> str:
    t = clean(value)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9/_-]{0,14}", t):
        fail(f"{label} \"{t}\" should be like 12 or 8A-12 (letters, digits, - and /).")
    return (t.lstrip("0") or "0") if t.isdigit() else t.upper()


def roll_sort(r: str):
    return (0, int(r), "") if r.isdigit() else (1, 0, r)


def mark(value, total: Fraction, label: str):
    """Fraction of marks, or None for absent."""
    t = clean(value)
    if key(t) in ABSENT:
        return None
    m = frac(t, label, float(total))
    return m


def load(path: Path) -> dict:
    """{(exam key, class key): {"exam", "class", "names": {roll: name}, "totals": {subject: total},
    "subjects": [names in order], "marks": {(roll, subject key): Fraction | None}}}"""
    rows = read_book(path, COLUMNS)
    sets: dict = {}
    for n, e in rows:
        exam = at_row(n, text, e["Exam"], "Exam", max_len=60)
        cls = at_row(n, text, e["Class"], "Class", max_len=30)
        s = sets.setdefault((key(exam), key(cls)), {"exam": exam, "class": cls, "names": {}, "totals": {},
                                                    "subjects": {}, "marks": {}})
        r = at_row(n, roll, e["Roll no"])
        name = at_row(n, text, e["Name"], "Name", max_len=60)
        if r in s["names"] and key(s["names"][r]) != key(name):
            fail(f"Row {n} of the book: roll no {r} is {s['names'][r]}, not {name}.")
        s["names"].setdefault(r, name)
        subj = at_row(n, text, e["Subject"], "Subject", max_len=40)
        total = at_row(n, frac, e["Total"], "Total", MAX_TOTAL)
        if total == 0:
            fail(f"Row {n} of the book: Total must be greater than 0.")
        sk = key(subj)
        if sk in s["totals"] and s["totals"][sk] != total:
            fail(f"Row {n} of the book: {subj} is out of {show(s['totals'][sk])} in other rows, not {show(total)}.")
        s["totals"][sk] = total
        s["subjects"].setdefault(sk, subj)
        s["marks"][(r, sk)] = at_row(n, mark, e["Marks"], total, f"Marks of roll no {r} in {subj}")
    return sets


def which(sets: dict, v: dict, *, may_be_new: bool = False):
    exam = text(v.get("exam"), "Exam", max_len=60)
    cls = text(v.get("class"), "Class", max_len=30)
    k = (key(exam), key(cls))
    if k not in sets and not may_be_new:
        known = sorted({f"{s['exam']} / {s['class']}" for s in sets.values()})
        fail(f"No marks for {exam}, class {cls} in this book yet." + (f" It has: {'; '.join(known)}." if known else ""))
    return exam, cls, sets.get(k)


def enter(path: Path, sets: dict, v: dict) -> str:
    exam, cls, s = which(sets, v, may_be_new=True)
    subj = text(v.get("subject"), "Subject", max_len=40)
    total = frac(v.get("total"), "Total marks", MAX_TOTAL)
    if total == 0:
        fail("Total marks must be greater than 0.")
    sk = key(subj)
    if s and sk in s["totals"]:
        if s["totals"][sk] != total:
            fail(f"{s['subjects'][sk]} is out of {show(s['totals'][sk])} in this exam. Use the same total marks.")
        subj = s["subjects"][sk]
    lines = [ln for ln in str(v.get("marks") or "").splitlines() if ln.strip()]
    if not lines:
        fail("Type the marks, one student per line: Roll | Name | Marks, e.g. 12 | Ali Raza | 67 (A = absent).")
    if len(lines) > MAX_STUDENTS:
        fail(f"At most {MAX_STUDENTS} students at a time.")
    new_rows, seen = [], {}
    names = dict(s["names"]) if s else {}
    for i, ln in enumerate(lines, 1):
        parts = [p.strip() for p in re.split(r"\s*[|\t,]\s*", ln.strip())]
        if len(parts) == 2:
            r, name, m = parts[0], "", parts[1]
        elif len(parts) == 3:
            r, name, m = parts
        else:
            fail(f"Line {i} \"{clean(ln)}\" should be Roll | Name | Marks (or Roll | Marks for a known student).")
        try:
            r = roll(r)
            if r in seen:
                fail(f"roll no {r} is on line {seen[r]} too.")
            seen[r] = i
            if name:
                name = text(name, "Name", max_len=60)
                if r in names and key(names[r]) != key(name):
                    fail(f"roll no {r} is {names[r]} in this class, not {name}.")
            elif r in names:
                name = names[r]
            else:
                fail(f"roll no {r} is new: give the name too (Roll | Name | Marks).")
            names.setdefault(r, name)
            mk = mark(m, total, "Marks")
        except InputError as e:
            fail(f"Line {i}: {e}")
        new_rows.append({"Exam": exam if not s else s["exam"], "Class": cls if not s else s["class"], "Roll no": r,
                         "Name": names[r], "Subject": subj, "Marks": "A" if mk is None else show(mk), "Total": show(total)})
    again = [r["Roll no"] for r in new_rows if s and (r["Roll no"], sk) in s["marks"]]
    if again and not v.get("replace"):
        fail(f"{subj} marks are already in the book for roll no {', '.join(again[:10])}"
             f"{' ...' if len(again) > 10 else ''}. Tick Replace marks already entered to correct them.")
    existed = path.exists()
    size = path.stat().st_size if existed else 0
    try:
        for r in new_rows:
            append_row(path, COLUMNS, r, refuse_duplicate=False)
        load(path)
    except InputError as e:
        try:
            if existed:
                with open(path, "r+b") as f:
                    f.truncate(size)
            elif path.exists():
                path.unlink()
        except OSError:
            pass
        fail(f"The marks were not added, because the book would then be wrong: {e}")
    return (f"{len(new_rows)} {subj} mark{'s' if len(new_rows) != 1 else ''} added" +
            (f" ({len(again)} replaced)" if again else "") + ". ")


def results(s: dict, pass_pct: Fraction, scale) -> list[dict]:
    subs = list(s["subjects"])
    out = []
    for r, name in s["names"].items():
        got, full, failed, missing, absent = Fraction(0), Fraction(0), [], [], []
        for sk in subs:
            if (r, sk) not in s["marks"]:
                missing.append(s["subjects"][sk])
                continue
            m, t = s["marks"][(r, sk)], s["totals"][sk]
            full += t
            if m is None:
                absent.append(s["subjects"][sk])
                failed.append(s["subjects"][sk])
                continue
            got += m
            if m * 100 < pass_pct * t:
                failed.append(s["subjects"][sk])
        p = pct(got, full) if full else Decimal(0)
        out.append({"roll": r, "name": name, "got": got, "full": full, "pct": p, "grade": grade(p, scale),
                    "failed": failed, "missing": missing, "absent": absent, "complete": not missing})
    done = sorted((x for x in out if x["complete"]), key=lambda x: -x["got"])
    for i, x in enumerate(done):
        x["pos"] = i + 1 if i == 0 or x["got"] != done[i - 1]["got"] else done[i - 1]["pos"]
    return sorted(out, key=lambda x: roll_sort(x["roll"]))


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def run(v: dict) -> Result:
    action = clean(v.get("action")) or RESULT
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != ENTER)
    pass_pct = frac(clean(v.get("pass_pct")) or "33", "Pass mark (%)", 100)
    scale = parse_scale(v.get("scale"))
    sets = load(path) if path.is_file() else {}
    done = enter(path, sets, v) if action == ENTER else ""
    if done:
        sets = load(path)
    exam, cls, s = which(sets, v)
    title = f"{s['exam']}, class {s['class']}"
    res = results(s, pass_pct, scale)
    subs = list(s["subjects"])
    if action in (RESULT, ENTER):
        rows = []
        for x in res:
            marks = []
            for sk in subs:
                m = s["marks"].get((x["roll"], sk), "missing")
                marks.append("missing" if m == "missing" else "A" if m is None else show(m))
            outcome = ("Incomplete" if not x["complete"] else
                       "Pass" if not x["failed"] else "Fail: " + ", ".join(x["failed"]))
            rows.append([x["roll"], x["name"], *marks, f"{show(x['got'])} / {show(x['full'])}", f"{x['pct']:.2f}",
                         x["grade"] if x["complete"] else "", outcome, ordinal(x["pos"]) if x["complete"] else ""])
        complete = [x for x in res if x["complete"]]
        passed = [x for x in complete if not x["failed"]]
        top = [x for x in complete if x.get("pos") == 1]
        items = [(title, f"{len(passed)} of {len(complete)} passed" if complete else "no complete results yet"),
                 ("Students", str(len(res))), ("Failed", str(len(complete) - len(passed))),
                 ("Incomplete (marks missing)", str(len(res) - len(complete))),
                 ("Class average", f"{sum(x['pct'] for x in complete) / len(complete):.2f}%" if complete else "-"),
                 ("First position", ", ".join(f"{x['name']} ({x['pct']:.2f}%)" for x in top) or "-")]
        cols = ["Roll", "Name"] + [f"{s['subjects'][sk]} ({show(s['totals'][sk])})" for sk in subs] + \
               ["Total", "%", "Grade", "Result", "Position"]
        note = (f"Pass mark {show(pass_pct)}% in every subject. Equal totals share a position. "
                "Students with a subject missing get no position until it is entered.")
    elif action == SUBJECTS:
        rows = []
        for sk in subs:
            t = s["totals"][sk]
            entered = [(x, s["marks"][(x["roll"], sk)]) for x in res if (x["roll"], sk) in s["marks"]]
            present = [(x, m) for x, m in entered if m is not None]
            passed = sum(1 for _, m in present if m * 100 >= pass_pct * t)
            avg = sum(m for _, m in present) / len(present) if present else None
            hi = max(present, key=lambda p: p[1]) if present else None
            lo = min(present, key=lambda p: p[1]) if present else None
            rows.append([s["subjects"][sk], show(t), len(entered), len(res) - len(entered), len(entered) - len(present),
                         show(avg) if avg is not None else "", f"{pct(avg, t):.2f}%" if avg is not None else "",
                         f"{show(hi[1])} {hi[0]['name']}" if hi else "", f"{show(lo[1])} {lo[0]['name']}" if lo else "",
                         f"{pct(passed, len(entered)):.2f}%" if entered else ""])
        items = [(title, f"{len(subs)} subject{'s' if len(subs) != 1 else ''}"), ("Students", str(len(res))),
                 ("Marks entered", str(len(s["marks"]))),
                 ("Marks still missing", str(len(res) * len(subs) - len(s["marks"])))]
        cols = ["Subject", "Out of", "Entered", "Missing", "Absent", "Average", "Average %", "Highest", "Lowest",
                "Passed"]
        note = "Average, highest and lowest are of the students present. Passed counts absent students as failed."
    else:
        rows = [[x["roll"], x["name"], m] for x in res for m in x["missing"]]
        items = [(title, f"{len(rows)} mark{'s' if len(rows) != 1 else ''} missing"), ("Students", str(len(res))),
                 ("Students with marks missing", str(sum(1 for x in res if x["missing"]))),
                 ("Subjects", ", ".join(s["subjects"][sk] for sk in subs))]
        cols = ["Roll", "Name", "Missing subject"]
        note = "A student is missing a subject when other students have marks in it."
    return Result(items=items, columns=cols, rows=rows, note=done + note)
