"""Snippet Library core: pieces of code kept offline in a CSV library, with search by words, language and tags.

Each snippet is one row (Added, Title, Language, Tags, Code, Entry). Replacing a snippet adds an "Updated" row
and removing one adds a "Removed" row, so older versions stay in the file as history and nothing is rewritten.
Code keeps its line breaks, indents and tabs (spaces at line ends are trimmed). Code that starts with = + - or @
is stored with a leading ' so Excel shows it as text, and comes back exactly as typed. A snippet is at most
32,000 characters, so the file stays safe to open in Excel (a cell holds at most 32,767). The language can be
typed, taken from a code file's extension, or guessed from the code (and the guess is said to be one).
"""
from __future__ import annotations

# ---------- the book file: a CSV kept by the user, also readable in Excel ----------
# (the same small helpers are used by each smallApps book; kept in this file so the app stands alone)
import csv
import difflib
import io
import re
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from smallapps_win.spec import InputError, fail, number
from smallapps_win.files import csv_safe_cell

MAX_FILE = 50 * 1024 * 1024    # bytes; a book this big is not a personal book
MAX_TEXT = 120
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
FULL_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
               "november", "december"]
CSV_TYPES = [("CSV book", "*.csv"), ("All files", "*.*")]


def clean(value) -> str:
    """Trim and collapse runs of spaces, tabs and line breaks."""
    return " ".join(str(value if value is not None else "").split())


def key(value) -> str:
    """How names are matched: 'pay  BILLS ' and 'Pay bills' are the same."""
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


def long_text(value, label: str, *, required: bool = True, max_len: int = 20000) -> str:
    """Text that keeps its line breaks and indents (only blank lines at the ends are trimmed)."""
    t = str(value if value is not None else "").replace("\r\n", "\n").replace("\r", "\n")
    t = "\n".join(line.rstrip() for line in t.split("\n")).strip("\n")
    if required and not t.strip():
        fail(f"Enter the {label.lower()}.")
    if len(t) > max_len:
        fail(f"{label} is too long (at most {max_len:,} characters).")
    if "\x00" in t:
        fail(f"{label} has a hidden NUL character in it; paste it as plain text.")
    return t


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


def parse_time(value, label: str) -> time:
    """9:30, 09:30, 21:30, 9:30 pm, 9 pm or 9.30 -> a time of day."""
    t = clean(value).lower().replace(" ", "")
    m = re.fullmatch(r"(\d{1,2})(?:[:.](\d{2}))?(?:[:.](\d{2}))?(am|pm|a\.m\.|p\.m\.)?", t)
    if not m or (m[2] is None and not m[4]):
        fail(f"{label} \"{clean(value)}\" is not a time. Write it like 9:30, 21:30 or 9:30 pm.")
    h, mi, s = int(m[1]), int(m[2] or 0), int(m[3] or 0)
    if m[4]:
        if not 1 <= h <= 12:
            fail(f"{label} \"{clean(value)}\": with am or pm the hour must be 1 to 12.")
        h = h % 12 + (12 if m[4].startswith("p") else 0)
    if h > 23 or mi > 59 or s > 59:
        fail(f"{label} \"{clean(value)}\" is not a time of day (00:00 to 23:59).")
    return time(h, mi, s)


def show_time(t: time) -> str:
    return f"{t.hour:02d}:{t.minute:02d}"


def book_path(value, *, must_exist: bool, what: str = "book") -> Path:
    t = clean(value).strip('"')
    if not t:
        fail(f"Choose the {what} file (a .csv file; type a new name to start a new {what}).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".xlsm", ".ods"):
        fail(f"{p.name} is an Excel file. Use a .csv {what} (Excel can open and save CSV).")
    if p.suffix.lower() not in (".csv", ".txt"):
        fail(f"{p.name} is not a .csv file. Give the {what} a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a {what} file.")
    if must_exist and not p.is_file():
        fail(f"There is no {what} at {p} yet. Add the first entry to start it.")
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
    try:
        rows = list(csv.reader(io.StringIO(body, newline=""), delimiter=delim))
    except csv.Error as e:
        fail(f"{path.name} is not a readable CSV file ({e}).")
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


def read_book(path: Path, columns: list[str], keep: tuple[str, ...] = ()) -> list[tuple[int, dict]]:
    """[(row number, {column: text})] for every non-blank row under the header. Columns in `keep` keep
    their line breaks (long texts); the others are trimmed to one line."""
    if not path.is_file():
        return []
    _, _, _, rows, where, h = _table(path, columns)
    out = []
    for i in range(h + 1 if h is not None else 0, len(rows)):
        r = rows[i]
        if not any(c.strip() for c in r):
            continue
        out.append((i + 1, {col: (cell_in(r[j]) if col in keep else cell_in(clean(r[j]))) if j < len(r) else ""
                            for col, j in where.items()}))
    return out


def at_row(n: int, fn, *args, **kw):
    """Run a check on one row of the file; a problem names the row so it can be fixed in Excel."""
    try:
        return fn(*args, **kw)
    except InputError as e:
        fail(f"Row {n} of the book: {e}")


def append_rows(path: Path, columns: list[str], new_rows: list[dict], *, refuse_duplicate: bool = True) -> int:
    """Add rows at the end of the book (created with a header if new). Never rewrites old rows.
    Returns the row number of the first new row (the header is row 1)."""
    try:
        if not path.exists():
            buf = io.StringIO()
            w = csv.writer(buf, lineterminator="\r\n")
            w.writerow(columns)
            for values in new_rows:
                w.writerow([cell_out(values.get(c, "")) for c in columns])
            with open(path, "x", encoding="utf-8-sig", newline="") as f:  # BOM: Excel shows Urdu letters
                f.write(buf.getvalue())
            return 2
        raw, enc, delim, rows, where, h = _table(path, columns)
        if enc == "utf-16":
            fail(f"{path.name} is saved as Unicode text. In Excel use Save As, CSV UTF-8, then try again.")
        width = max([len(rows[h])] + [j + 1 for j in where.values()]) if h is not None else len(columns)
        lines = []
        for values in new_rows:
            if h is None:
                lines.append([cell_out(values.get(c, "")) for c in columns])
                continue
            line = [""] * width
            for col, j in where.items():
                line[j] = cell_out(values.get(col, ""))
            lines.append(line)
        last = next((r for r in reversed(rows) if any(c.strip() for c in r)), None)

        def padded(r):
            return [clean(c) for c in r] + [""] * (width - len(r))
        if refuse_duplicate and last is not None and h is not None and rows.index(last) > h and lines \
                and padded(last) == padded(lines[0]):
            fail("This entry is exactly the same as the last row of the book, so it was not added twice. "
                 "If it really is a second entry, add a note to tell them apart.")
        nl = "\r\n" if b"\r\n" in raw or not raw else "\n"
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=delim, lineterminator=nl)
        if h is None:
            w.writerow(columns)
        w.writerows(lines)
        data = ("" if not raw or raw.endswith((b"\n", b"\r")) or h is None else nl) + buf.getvalue()
        if h is None and raw.strip():
            data = nl + data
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


def add_checked(path: Path, columns: list[str], new_rows, check, *, refuse_duplicate: bool = True) -> int:
    """append_rows, then read the whole book back with `check`. If the new rows would make the book
    wrong the file is put back exactly as it was."""
    if isinstance(new_rows, dict):
        new_rows = [new_rows]
    existed = path.exists()
    size = path.stat().st_size if existed else 0
    n = append_rows(path, columns, new_rows, refuse_duplicate=refuse_duplicate)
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
                 f"Delete the rows from row {n} in Excel.")
        fail(f"This entry was not added, because the book would then be wrong: {e}")
    return n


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

COLUMNS = ["Added", "Title", "Language", "Tags", "Code", "Entry"]
ADDED, UPDATED, REMOVED = "Added", "Updated", "Removed"
SEARCH, SHOW, ADD, ADD_FILE, REPLACE, REMOVE = ("Search or list snippets", "Show a snippet", "Add a snippet",
                                                "Add a snippet from a code file", "Replace a snippet",
                                                "Remove a snippet")
ACTIONS = [SEARCH, SHOW, ADD, ADD_FILE, REPLACE, REMOVE]
MAX_CODE = 32000        # characters; an Excel cell holds at most 32,767, so the library stays safe to open there
MAX_SOURCE = 1024 * 1024
EXTENSIONS = {".py": "Python", ".pyw": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".ts": "TypeScript",
              ".tsx": "TypeScript", ".jsx": "JavaScript", ".sql": "SQL", ".sh": "Bash", ".bash": "Bash",
              ".ps1": "PowerShell", ".bat": "Batch", ".cmd": "Batch", ".cs": "C#", ".java": "Java", ".kt": "Kotlin",
              ".kts": "Kotlin", ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++", ".hpp": "C++", ".go": "Go",
              ".rs": "Rust", ".php": "PHP", ".rb": "Ruby", ".html": "HTML", ".htm": "HTML", ".css": "CSS",
              ".scss": "CSS", ".json": "JSON", ".xml": "XML", ".yml": "YAML", ".yaml": "YAML", ".md": "Markdown",
              ".r": "R", ".swift": "Swift", ".dart": "Dart", ".vb": "VB.NET", ".lua": "Lua", ".txt": "Text",
              ".ini": "INI", ".toml": "TOML", ".dockerfile": "Dockerfile", ".m": "MATLAB"}


def language_of(value) -> str:
    t = text(value, "Language", required=False, max_len=30)
    if t and not re.fullmatch(r"[\w#+.\- ]+", t):
        fail(f"Language \"{t}\" should be a name like Python, C# or SQL.")
    return t


def guess(code: str) -> str:
    """A best guess from the text itself; shown as a guess and easy to correct."""
    c = code
    if re.search(r"^\s*(def |class \w+.*:|import \w+|from \w+ import )", c, re.M) and ":" in c:
        return "Python"
    if re.search(r"\b(SELECT|INSERT INTO|UPDATE \w+ SET|CREATE TABLE|DELETE FROM)\b", c, re.I) and \
            re.search(r"\b(FROM|INTO|SET|TABLE)\b", c, re.I):
        return "SQL"
    if re.search(r"^\s*#include\s*<", c, re.M):
        return "C++" if re.search(r"std::|cout|<iostream>", c) else "C"
    if re.search(r"^\s*(using System|namespace \w+|public (static )?(class|void))", c, re.M) and ";" in c:
        return "C#" if "using System" in c or "Console." in c else "Java"
    if re.search(r"\b(function\s*\w*\s*\(|const \w+\s*=|let \w+\s*=|=>|console\.log)", c):
        return "JavaScript"
    if re.search(r"^\s*<(!DOCTYPE|html|div|body|p)\b", c, re.I | re.M):
        return "HTML"
    if re.search(r"^\s*(Get-|Set-|Write-Host|\$\w+\s*=)", c, re.M):
        return "PowerShell"
    if re.search(r"^#!/bin/(ba)?sh|^\s*(echo|cd|export|sudo) ", c, re.M):
        return "Bash"
    return "Text"


def tags_of(value) -> list[str]:
    out, seen = [], set()
    for t in re.split(r"[,\s]+", clean(value)):
        t = t.lstrip("#")
        if not t:
            continue
        if not re.fullmatch(r"[^\W_][\w.+#-]{0,29}", t):
            fail(f"Tag \"{t}\" should be one word (letters, digits, . + # -, at most 30 characters).")
        if key(t) not in seen:
            seen.add(key(t))
            out.append(t)
    if len(out) > 15:
        fail("Use at most 15 tags on one snippet.")
    return out


def code_of(value) -> str:
    return long_text(value, "Code", max_len=MAX_CODE)


def load(path: Path) -> dict[str, dict]:
    snips: dict[str, dict] = {}
    for n, e in read_book(path, COLUMNS, keep=("Code",)):
        d = at_row(n, parse_date, e["Added"], "Added")
        title = at_row(n, text, e["Title"], "Title", max_len=100)
        k = key(title)
        entry = key(e["Entry"])
        if entry == key(REMOVED):
            if k not in snips:
                fail(f"Row {n} of the book: removes \"{title}\", which is not in the library.")
            del snips[k]
            continue
        rec = {"row": n, "added": d, "changed": d, "title": title, "language": at_row(n, language_of, e["Language"]),
               "tags": at_row(n, tags_of, e["Tags"]), "code": at_row(n, code_of, e["Code"])}
        if entry == key(ADDED):
            if k in snips:
                fail(f"Row {n} of the book: \"{title}\" is already in the library (row {snips[k]['row']}).")
        elif entry == key(UPDATED):
            if k not in snips:
                fail(f"Row {n} of the book: replaces \"{title}\", which is not in the library.")
            rec["added"] = snips[k]["added"]
            rec["versions"] = snips[k].get("versions", 1) + 1
        else:
            fail(f"Row {n} of the book: Entry should be {ADDED}, {UPDATED} or {REMOVED}.")
        snips[k] = rec
    return snips


def row_of(rec: dict, entry: str, today: date) -> dict:
    return {"Added": show_date(today), "Title": rec["title"], "Language": rec["language"],
            "Tags": ", ".join(rec["tags"]), "Code": rec["code"], "Entry": entry}  # guarded by append_rows


def read_source(value) -> tuple[str, str, str]:
    """(code, language, title) from a code file."""
    t = clean(value).strip('"')
    if not t:
        fail("Choose the code file to add.")
    p = Path(t)
    if not p.is_file():
        fail(f"File not found: {p}")
    try:
        if p.stat().st_size > MAX_SOURCE:
            fail(f"{p.name} is larger than 1 MB; a snippet should be a short piece of code.")
        raw = p.read_bytes()
    except OSError as e:
        fail(f"{p.name} could not be read ({e.strerror or e}).")
    if b"\x00" in raw[:8192]:
        fail(f"{p.name} is not a text file (it looks like a program or picture).")
    try:
        body = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        body = raw.decode("cp1252", errors="replace")
    lang = EXTENSIONS.get(p.suffix.lower()) or ("Dockerfile" if p.name.lower() == "dockerfile" else "")
    return body, lang, p.stem[:100]


def lines(code: str) -> int:
    return code.count("\n") + 1


def first_line(code: str) -> str:
    line = next((ln.strip() for ln in code.split("\n") if ln.strip()), "")
    return line if len(line) <= 70 else line[:69] + "\u2026"


def listing(snips: dict, v: dict, note: str) -> Result:
    terms, tags = [], []
    for w in clean(v.get("words")).casefold().split():
        (tags if w.startswith("#") and len(w) > 1 else terms).append(w[1:] if w.startswith("#") and len(w) > 1 else w)
    lang = key(v.get("language")) if v.get("action") == SEARCH else ""
    found = []
    for s in snips.values():
        if lang and key(s["language"]) != lang:
            continue
        hay = "\n".join([s["title"], s["language"], " ".join(s["tags"]), s["code"]]).casefold()
        if all(t in hay for t in terms) and all(t in {key(x) for x in s["tags"]} for t in tags):
            found.append(s)
    found.sort(key=lambda s: (key(s["language"]), key(s["title"])))
    langs: dict[str, int] = {}
    for s in snips.values():
        langs[s["language"] or "Text"] = langs.get(s["language"] or "Text", 0) + 1
    top = sorted(langs.items(), key=lambda x: (-x[1], key(x[0])))[:4]
    return Result(items=[("Snippets found", f"{len(found):,} of {len(snips):,}"),
                         ("Languages", ", ".join(f"{l} ({c})" for l, c in top) or "none"),
                         ("Lines of code found", f"{sum(lines(s['code']) for s in found):,}")],
                  columns=["Title", "Language", "Tags", "Lines", "Last changed", "First line"],
                  rows=[[s["title"], s["language"], " ".join("#" + t for t in s["tags"]), lines(s["code"]),
                         show_date(s["changed"]), first_line(s["code"])] for s in found],
                  note=note + "Choose Show a snippet and type its title to see and copy the whole code.")


def pick(snips: dict, title) -> dict:
    if not clean(title):
        fail("Type the snippet's title, as in the list.")
    return snips[find_name(title, {k: s["title"] for k, s in snips.items()}, "snippet")]


def run(v: dict, today: date) -> Result:
    action = v.get("action") or SEARCH
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action not in (ADD, ADD_FILE), what="snippet library")
    snips = load(path)
    note = ""
    if action == SHOW:
        s = pick(snips, v.get("title"))
        return Result(items=[("Title", s["title"]), ("Language", s["language"] or "Text"),
                             ("Lines", str(lines(s["code"]))), ("Tags", " ".join("#" + t for t in s["tags"]) or "none"),
                             ("Last changed", show_date(s["changed"]) + (f" (version {s['versions']})"
                                                                          if s.get("versions") else ""))],
                      text=s["code"], note="Use Copy, or select the code in the box.")
    if action in (ADD, ADD_FILE):
        if action == ADD_FILE:
            body, lang, stem = read_source(v.get("source"))
            code = code_of(body)
            title = text(v.get("title"), "Title", required=False, max_len=100) or text(stem, "Title", max_len=100)
            language = language_of(v.get("language")) or lang
        else:
            title = text(v.get("title"), "Title", max_len=100)
            code = code_of(v.get("code"))
            language = language_of(v.get("language"))
        guessed = not language
        language = language or guess(code)
        if key(title) in snips:
            fail(f"There is already a snippet called \"{snips[key(title)]['title']}\". Choose Replace a snippet "
                 "to change it, or use another title.")
        rec = {"title": title, "language": language, "tags": tags_of(v.get("tags")), "code": code}
        add_checked(path, COLUMNS, row_of(rec, ADDED, today), load)
        note = f"Added \"{title}\" ({language}{', guessed from the code' if guessed else ''}). "
    elif action == REPLACE:
        old = pick(snips, v.get("title"))
        rec = {"title": old["title"], "language": language_of(v.get("language")) or old["language"],
               "tags": tags_of(v.get("tags")) if clean(v.get("tags")) else old["tags"],
               "code": code_of(v.get("code")) if str(v.get("code") or "").strip() else old["code"]}
        if all(rec[f] == old[f] for f in ("language", "tags", "code")):
            fail("Nothing to change: type the new code, language or tags (empty boxes keep what is there).")
        add_checked(path, COLUMNS, row_of(rec, UPDATED, today), load)
        note = f"Replaced \"{old['title']}\"; the old version stays in the file as history. "
    elif action == REMOVE:
        old = pick(snips, v.get("title"))
        add_checked(path, COLUMNS, {"Added": show_date(today), "Title": old["title"], "Entry": REMOVED}, load,
                    refuse_duplicate=False)
        note = f"Removed \"{old['title']}\"; it stays in the file as history. "
    snips = load(path)
    if not snips:
        fail(f"The snippet library {path.name} is empty. Add a snippet to start it.")
    return listing(snips, v if action == SEARCH else {}, note)
