"""Quran Reading Tracker core: a log of daily recitation kept in a CSV file, and the progress it adds up to.

Each reading is a range of ayahs, typed the way people say it: 2:142 to 2:252, Baqarah 142, Surah 36
(the whole surah), Juz 3 or Para 3 (the whole juz). The log is a CSV file the user chooses (it opens in
Excel); rows are only ever added at the end, and a row that would make the log wrong is taken out again.

Progress follows the standard Hafs count of 6,236 ayahs in 114 surahs and the usual 30 juz (para)
boundaries. A khatm (complete reading) is counted when every ayah has been read since the last khatm, in
any order; reading an ayah twice does not count it twice. Streaks count calendar days with at least one
reading. Pace and the finish estimate use the last 30 days.
"""
from __future__ import annotations

import csv
import difflib
import io
import math
import re
from datetime import date, timedelta
from pathlib import Path

from smallapps_win.spec import InputError, Result, fail, number
from smallapps_win.files import csv_safe_cell

MAX_FILE = 50 * 1024 * 1024
MAX_TEXT = 120
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
FULL_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
               "november", "december"]
CSV_TYPES = [("CSV log", "*.csv"), ("All files", "*.*")]
COLUMNS = ["Date", "From", "To", "Ayahs", "Note"]
ACTIONS = ["Add a reading", "Show progress"]

# Ayahs in each surah (Hafs, Kufan count). They add up to 6,236.
AYAHS = [7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43, 52, 99, 128, 111, 110, 98, 135, 112, 78, 118,
         64, 77, 227, 93, 88, 69, 60, 34, 30, 73, 54, 45, 83, 182, 88, 75, 85, 54, 53, 89, 59, 37, 35, 38, 29, 18,
         45, 60, 49, 62, 55, 78, 96, 29, 22, 24, 13, 14, 11, 11, 18, 12, 12, 30, 52, 52, 44, 28, 28, 20, 56, 40, 31,
         50, 40, 46, 42, 29, 19, 36, 25, 22, 17, 19, 26, 30, 20, 15, 21, 11, 8, 8, 19, 5, 8, 8, 11, 11, 8, 3, 9, 5, 4,
         7, 3, 6, 3, 5, 4, 5, 6]
NAMES = ["Al-Fatihah", "Al-Baqarah", "Al-Imran", "An-Nisa", "Al-Ma'idah", "Al-An'am", "Al-A'raf", "Al-Anfal",
         "At-Tawbah", "Yunus", "Hud", "Yusuf", "Ar-Ra'd", "Ibrahim", "Al-Hijr", "An-Nahl", "Al-Isra", "Al-Kahf",
         "Maryam", "Ta-Ha", "Al-Anbiya", "Al-Hajj", "Al-Mu'minun", "An-Nur", "Al-Furqan", "Ash-Shu'ara", "An-Naml",
         "Al-Qasas", "Al-Ankabut", "Ar-Rum", "Luqman", "As-Sajdah", "Al-Ahzab", "Saba", "Fatir", "Ya-Sin",
         "As-Saffat", "Sad", "Az-Zumar", "Ghafir", "Fussilat", "Ash-Shura", "Az-Zukhruf", "Ad-Dukhan", "Al-Jathiyah",
         "Al-Ahqaf", "Muhammad", "Al-Fath", "Al-Hujurat", "Qaf", "Adh-Dhariyat", "At-Tur", "An-Najm", "Al-Qamar",
         "Ar-Rahman", "Al-Waqi'ah", "Al-Hadid", "Al-Mujadilah", "Al-Hashr", "Al-Mumtahanah", "As-Saff",
         "Al-Jumu'ah", "Al-Munafiqun", "At-Taghabun", "At-Talaq", "At-Tahrim", "Al-Mulk", "Al-Qalam", "Al-Haqqah",
         "Al-Ma'arij", "Nuh", "Al-Jinn", "Al-Muzzammil", "Al-Muddaththir", "Al-Qiyamah", "Al-Insan", "Al-Mursalat",
         "An-Naba", "An-Nazi'at", "Abasa", "At-Takwir", "Al-Infitar", "Al-Mutaffifin", "Al-Inshiqaq", "Al-Buruj",
         "At-Tariq", "Al-A'la", "Al-Ghashiyah", "Al-Fajr", "Al-Balad", "Ash-Shams", "Al-Layl", "Ad-Duha",
         "Ash-Sharh", "At-Tin", "Al-Alaq", "Al-Qadr", "Al-Bayyinah", "Az-Zalzalah", "Al-Adiyat", "Al-Qari'ah",
         "At-Takathur", "Al-Asr", "Al-Humazah", "Al-Fil", "Quraysh", "Al-Ma'un", "Al-Kawthar", "Al-Kafirun",
         "An-Nasr", "Al-Masad", "Al-Ikhlas", "Al-Falaq", "An-Nas"]
# First ayah (surah, ayah) of each of the 30 juz (para).
JUZ = [(1, 1), (2, 142), (2, 253), (3, 93), (4, 24), (4, 148), (5, 82), (6, 111), (7, 88), (8, 41), (9, 93), (11, 6),
       (12, 53), (15, 1), (17, 1), (18, 75), (21, 1), (23, 1), (25, 21), (27, 56), (29, 46), (33, 31), (36, 28),
       (39, 32), (41, 47), (46, 1), (51, 31), (58, 1), (67, 1), (78, 1)]
# Other common spellings (as written in Pakistan and India).
ALIASES = {"yaseen": 36, "yasin": 36, "rehman": 55, "rahman": 55, "aleimran": 3, "aalimran": 3, "aaleimran": 3,
           "imran": 3, "baqara": 2, "fatiha": 1, "nisaa": 4, "maidah": 5, "anaam": 6, "araf": 7, "taubah": 9,
           "tauba": 9, "tawba": 9, "kahaf": 18, "mariam": 19, "taha": 20, "noor": 24, "luqmaan": 31, "sajda": 32,
           "waqia": 56, "waqiah": 56, "mulk": 67, "muzammil": 73, "muddassir": 74, "naba": 78, "ikhlaas": 112,
           "kausar": 108, "kauthar": 108, "kafiroon": 109, "falaq": 113, "naas": 114, "lahab": 111, "tabbat": 111,
           "dahr": 76, "bani israil": 17, "baniisrail": 17, "momin": 40, "mumin": 40, "hameem sajdah": 41,
           "hamimsajdah": 41, "hameemsajdah": 41, "inshirah": 94, "alamnashrah": 94, "teen": 95, "zilzal": 99,
           "zalzala": 99, "quraish": 106, "maun": 107, "nasr": 110, "asr": 103, "feel": 105, "fil": 105}
TOTAL = sum(AYAHS)
_START = [0]
for _n in AYAHS:
    _START.append(_START[-1] + _n)   # _START[s - 1] = ayahs before surah s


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



# ---------- ayah references ----------

def index(s: int, a: int) -> int:
    """Surah s, ayah a -> 0-based position in the whole Quran (0 .. 6235)."""
    return _START[s - 1] + a - 1


def ref(i: int) -> tuple[int, int]:
    s = next(k for k in range(1, 115) if _START[k] > i)
    return s, i - _START[s - 1] + 1


def show_ref(i: int) -> str:
    s, a = ref(i)
    return f"{s}:{a}"


def store_ref(i: int) -> str:
    """How a position is written in the log: '2:142 (Al-Baqarah)'. The name keeps Excel from reading 1:7 as
    the time 01:07 when the log is opened and saved there."""
    s, a = ref(i)
    return f"{s}:{a} ({NAMES[s - 1]})"


def juz_of(i: int) -> int:
    return max(j for j in range(1, 31) if index(*JUZ[j - 1]) <= i)


def juz_range(j: int) -> tuple[int, int]:
    start = index(*JUZ[j - 1])
    end = index(*JUZ[j]) - 1 if j < 30 else TOTAL - 1
    return start, end


def _norm(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower())


_ARTICLE = re.compile(r"^(al|an|ash|as|at|az|ad|adh|ar|aal|aale|ale)[- ']")
_LOOKUP: dict[str, int] = {}
for _i, _name in enumerate(NAMES, 1):
    _LOOKUP[_norm(_name)] = _i
    _LOOKUP[_norm(_ARTICLE.sub("", _name.lower()))] = _i
for _k, _v in ALIASES.items():
    _LOOKUP.setdefault(_norm(_k), _v)


def surah_number(name: str, label: str) -> int:
    n = _norm(name)
    if n in _LOOKUP:
        return _LOOKUP[n]
    n2 = _norm(_ARTICLE.sub("", name.strip().lower()))
    if n2 in _LOOKUP:
        return _LOOKUP[n2]
    close = difflib.get_close_matches(n2 or n, list(_LOOKUP), n=3, cutoff=0.7)
    hint = ""
    if close:
        hint = " Did you mean " + ", ".join(sorted({NAMES[_LOOKUP[c] - 1] for c in close})) + "?"
    fail(f'{label}: "{clean(name)}" is not a surah name this app knows. Use the surah number instead, '
         f"e.g. 36:1.{hint}")


def surah_in_range(s: int, label: str) -> int:
    if not 1 <= s <= 114:
        fail(f"{label}: there is no surah {s} (surahs are numbered 1 to 114).")
    return s


def ayah_in_range(s: int, a: int, label: str) -> int:
    if not 1 <= a <= AYAHS[s - 1]:
        fail(f"{label}: surah {s} ({NAMES[s - 1]}) has {AYAHS[s - 1]} ayahs, so there is no ayah {a}.")
    return a


def parse_ref(value, label: str, end: bool) -> int:
    """A position from '2:142', '2 142', 'Baqarah 142', 'Surah 36', '36', 'Juz 3' or 'Para 3'.
    A whole surah or juz means its first ayah (end=False) or its last ayah (end=True)."""
    t = re.sub(r"\s*\([^()]*\)$", "", clean(value).replace("\u2019", "'"))   # '2:142 (Al-Baqarah)'
    if not t:
        fail(f"Enter {label.lower()}, e.g. 2:142, Baqarah 142, Surah 36 or Juz 3.")
    m = re.fullmatch(r"(?i)(?:juz|juzz|para|parah|sipara|siparah)\s*(\d+)", t)
    if m:
        j = int(m[1])
        if not 1 <= j <= 30:
            fail(f"{label}: there is no Juz {j} (juz are numbered 1 to 30).")
        return juz_range(j)[1 if end else 0]
    t = re.sub(r"(?i)^(surah|surat|sura|soorah)\s+", "", t)
    m = re.fullmatch(r"(\d+)(?:\s*[:.,\s]\s*(\d+))?", t)
    if m:
        s = surah_in_range(int(m[1]), label)
    else:
        m = re.fullmatch(r"(.*?[A-Za-z'][A-Za-z' -]*?)(?:\s*[:.,\s]\s*(\d+))?", t)
        if not m:
            fail(f'{label} "{t}" is not a place in the Quran. Write it like 2:142, Baqarah 142 or Juz 3.')
        s = surah_number(m[1], label)
    if m[2] is None:
        return index(s, AYAHS[s - 1] if end else 1)
    return index(s, ayah_in_range(s, int(m[2]), label))


def reading_range(from_text, to_text) -> tuple[int, int]:
    a = parse_ref(from_text, "From", end=False)
    b = parse_ref(to_text if clean(to_text) else from_text, "To", end=True)
    if b < a:
        fail(f"To ({show_ref(b)}) comes before From ({show_ref(a)}). If you finished the Quran and began again, "
             "add two readings: one up to 114:6 and one from 1:1.")
    return a, b


# ---------- the log ----------

def log_entries(path: Path, today: date) -> list[dict]:
    rows = read_book(path, COLUMNS) if path.is_file() else []
    mf = month_first_file(rows, "Date")
    out = []
    for n, e in rows:
        d = at_row(n, parse_date, e["Date"], "Date", month_first=mf)
        if d > today:
            fail(f"Row {n} of the log: the date {show_date(d)} is in the future.")
        a, b = at_row(n, reading_range, e["From"], e["To"])
        out.append({"row": n, "date": d, "from": a, "to": b, "note": e["Note"]})
    out.sort(key=lambda r: (r["date"], r["row"]))
    return out


def progress(entries: list[dict], today: date) -> dict:
    seen = bytearray(TOTAL)
    covered = 0
    khatms: list[date] = []
    per_day: dict[date, int] = {}
    for e in entries:
        for i in range(e["from"], e["to"] + 1):
            if not seen[i]:
                seen[i] = 1
                covered += 1
        per_day[e["date"]] = per_day.get(e["date"], 0) + e["to"] - e["from"] + 1
        if covered == TOTAL:
            khatms.append(e["date"])
            seen, covered = bytearray(TOTAL), 0
    days = sorted(per_day)
    streak = 0
    if days and days[-1] >= today - timedelta(days=1):
        d = days[-1]
        while d in per_day:
            streak += 1
            d -= timedelta(days=1)
    best, run, prev = 0, 0, None
    for d in days:
        run = run + 1 if prev is not None and d - prev == timedelta(days=1) else 1
        best, prev = max(best, run), d
    window = [d for d in days if today - timedelta(days=29) <= d <= today]
    first = min(days) if days else today
    span = min(30, (today - first).days + 1)
    pace = sum(per_day[d] for d in window) / span if window else 0.0
    return {"seen": seen, "covered": covered, "khatms": khatms, "per_day": per_day, "streak": streak, "best": best,
            "pace": pace, "span": span, "last": entries[-1] if entries else None}


def run(v: dict, today: date) -> Result:
    action = v.get("action") or ACTIONS[0]
    if action not in ACTIONS:
        fail("Choose Add a reading or Show progress.")
    path = book_path(v.get("log"), must_exist=action == ACTIONS[1])
    target = parse_date(v.get("target"), "Finish by") if clean(v.get("target")) else None
    if target and target < today:
        fail(f"Finish by ({show_date(target)}) is in the past.")
    added = None
    if action == ACTIONS[0]:
        d = optional_date(v.get("date"), "Date", today)
        if d > today:
            fail(f"The date {show_date(d)} is in the future. Log a reading on or after the day it was read.")
        a, b = reading_range(v.get("from"), v.get("to"))
        note = text(v.get("note"), "Note", required=False)
        row = {"Date": show_date(d), "From": store_ref(a), "To": store_ref(b), "Ayahs": str(b - a + 1), "Note": note}
        add_checked(path, COLUMNS, row, lambda p: log_entries(p, today))
        added = (d, a, b)
    entries = log_entries(path, today)
    if not entries:
        fail(f"{path.name} has no readings yet. Add the first one.")
    p = progress(entries, today)
    remaining = TOTAL - p["covered"]
    items = []
    if added:
        d, a, b = added
        items.append(("Added", f"{show_ref(a)} to {show_ref(b)} ({b - a + 1:,} ayahs) on {show_date(d)}"))
    pct = p["covered"] * 100 / TOTAL
    items.append(("This khatm", f"{p['covered']:,} of {TOTAL:,} ayahs ({math.floor(pct * 10) / 10:.1f}%)"))
    k = p["khatms"]
    items.append(("Khatms completed", f"{len(k)}" + (f" (last on {show_date(k[-1])})" if k else "")))
    last = p["last"]
    nxt = last["to"] + 1 if last["to"] + 1 < TOTAL else 0
    s, a_ = ref(nxt)
    items.append(("Continue from", f"{s}:{a_} ({NAMES[s - 1]}), Juz {juz_of(nxt)}"))
    items.append(("Days with a reading", f"{len(p['per_day'])}; streak {p['streak']} day{'s' if p['streak'] != 1 else ''}"
                                         f", best {p['best']}"))
    items.append((f"Average (last {p['span']} day{'s' if p['span'] != 1 else ''})", f"{p['pace']:.1f} ayahs a day"))
    if remaining and p["pace"] > 0:
        days_left = math.ceil(remaining / p["pace"])
        items.append(("At this pace", f"khatm complete about {show_date(today + timedelta(days=days_left))} "
                                      f"({days_left:,} more days)"))
    if target:
        days = (target - today).days + 1
        need = math.ceil(remaining / days) if remaining else 0
        items.append(("To finish by " + show_date(target), f"{need:,} ayahs a day for {days} day{'s' if days != 1 else ''}"
                                                          " (today included)"))
    rows = []
    for j in range(1, 31):
        st, en = juz_range(j)
        read = sum(p["seen"][st:en + 1])
        size = en - st + 1
        rows.append([j, f"{show_ref(st)} to {show_ref(en)}", size, read,
                     "done" if read == size else f"{read * 100 // size}%"])
    done = sum(1 for r in rows if r[4] == "done")
    items.insert(1 if added else 0, ("Juz finished in this khatm", f"{done} of 30"))
    recent = [f"{show_date(e['date'])}: {show_ref(e['from'])} to {show_ref(e['to'])} ({e['to'] - e['from'] + 1} ayahs)"
              + (f" - {e['note']}" if e["note"] else "") for e in entries[-7:]]
    return Result(items=items, columns=["Juz", "Ayahs", "Size", "Read", "Done"], rows=rows,
                  text="Latest readings:\n" + "\n".join(reversed(recent)),
                  note="Counts use the standard 6,236-ayah (Hafs) numbering. A juz is done when every ayah in it has "
                       "been read in this khatm.")
