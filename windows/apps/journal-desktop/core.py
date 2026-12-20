"""Journal (desktop) core: a diary kept in a CSV file on your own computer, with search.

Each entry is one row (Date, Time, Mood, Tags, Entry) added at the end of the file; entries keep their line
breaks. Search finds entries that contain every word typed (case does not matter, part of a word counts:
"rain" finds "raining"), leaves out entries with a -word, keeps "a whole phrase" together and #tag picks
entries with that tag. "On this day" shows what was written on the same day and month in earlier years.
The journal is a plain file that never leaves the computer; it is not locked with a password (for that, keep
it in an encrypted folder or use Password-protected Notes).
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

COLUMNS = ["Date", "Time", "Mood", "Tags", "Entry"]
WRITE, SEARCH, ON_THIS_DAY = "Write an entry", "Search entries", "On this day in earlier years"
ACTIONS = [WRITE, SEARCH, ON_THIS_DAY]
NO_MOOD = "(none / any)"
MOODS = [NO_MOOD, "Great", "Good", "Okay", "Low", "Bad"]
MAX_ENTRY = 20000
MAX_SHOWN = 300            # full entries put in the text box
MAX_TEXT_OUT = 300_000     # characters in the text box


def tags_of(value) -> list[str]:
    """'family, Travel  #eid' -> ['family', 'Travel', 'eid'] (a tag is one word; repeats dropped)."""
    out, seen = [], set()
    for t in re.split(r"[,\s]+", clean(value)):
        t = t.lstrip("#")
        if not t:
            continue
        if not re.fullmatch(r"[^\W_][\w-]{0,29}", t):
            fail(f"Tag \"{t}\" should be one word of letters, digits or - (at most 30 characters).")
        if key(t) not in seen:
            seen.add(key(t))
            out.append(t)
    if len(out) > 10:
        fail("Use at most 10 tags on one entry.")
    return out


def mood_of(value) -> str:
    k = key(value)
    if not k or k == key(NO_MOOD):
        return ""
    for m in MOODS[1:]:
        if k == key(m):
            return m
    fail(f"Mood \"{clean(value)}\" should be one of: {', '.join(MOODS[1:])}.")


def load(path: Path) -> list[dict]:
    out = []
    for n, e in read_book(path, COLUMNS, keep=("Entry",)):
        d = at_row(n, parse_date, e["Date"], "Date")
        t = at_row(n, parse_time, e["Time"], "Time") if e["Time"] else None
        body = e["Entry"].strip("\n")
        if not body.strip():
            fail(f"Row {n} of the book: the entry is empty.")
        out.append({"row": n, "date": d, "time": t, "mood": at_row(n, mood_of, e["Mood"]),
                    "tags": at_row(n, tags_of, e["Tags"]), "text": body})
    out.sort(key=lambda x: (x["date"], x["time"] or time(), x["row"]))
    return out


def query(words: str):
    """'rain "long drive" -office #family' -> (must have, must not have, tags)."""
    s = str(words or "")
    if s.count('"') % 2:
        fail("A quote \" in the search is not closed.")
    want, avoid, tags = [], [], []
    for phrase, word in re.findall(r'(-?"[^"]*")|(\S+)', s):
        t = phrase or word
        neg = t.startswith("-") and len(t) > 1
        t = t[1:] if neg else t
        t = t.strip('"')
        if not t.strip():
            continue
        if t.startswith("#") and not neg:
            tags.append(key(t[1:]))
        else:
            (avoid if neg else want).append(" ".join(t.casefold().split()))
    if len(want) + len(avoid) + len(tags) > 20:
        fail("Use at most 20 search words.")
    return want, avoid, tags


def matches(e: dict, want, avoid, tags) -> bool:
    hay = " ".join(e["text"].casefold().split())
    etags = {key(t) for t in e["tags"]}
    return all(w in hay for w in want) and not any(w in hay for w in avoid) and all(t in etags for t in tags)


def preview(e: dict, want) -> str:
    flat = " ".join(e["text"].split())
    at = min((flat.casefold().find(w) for w in want if flat.casefold().find(w) >= 0), default=0)
    start = max(0, at - 30)
    piece = flat[start:start + 90]
    return ("\u2026" if start else "") + piece + ("\u2026" if start + 90 < len(flat) else "")


def word_count(t: str) -> int:
    """Words with at least one letter or digit (a bullet "-" is not a word)."""
    return sum(1 for w in t.split() if any(c.isalnum() for c in w))


def stamp(e: dict) -> str:
    return show_date(e["date"]) + (f" {show_time(e['time'])}" if e["time"] else "") + f" ({e['date']:%A})"


def listing(found: list[dict], total: int, want, title: str) -> Result:
    found = sorted(found, key=lambda e: (e["date"], e["time"] or time(), e["row"]), reverse=True)
    words = sum(word_count(e["text"]) for e in found)
    tag_count: dict[str, list] = {}
    for e in found:
        for t in e["tags"]:
            tag_count.setdefault(key(t), [t, 0])[1] += 1
    top = sorted(tag_count.values(), key=lambda x: (-x[1], key(x[0])))[:3]
    parts, size = [], 0
    for e in found[:MAX_SHOWN]:
        head = stamp(e) + (f" \u00b7 {e['mood']}" if e["mood"] else "") + \
            (f" \u00b7 #{' #'.join(e['tags'])}" if e["tags"] else "")
        block = f"{head}\n{'-' * len(head)}\n{e['text']}\n"
        if size + len(block) > MAX_TEXT_OUT:
            break
        parts.append(block)
        size += len(block)
    note = title
    if len(parts) < len(found):
        note += f" The text box holds the newest {len(parts)}; the table lists all {len(found)}."
    span = f"{show_date(found[-1]['date'])} to {show_date(found[0]['date'])}" if found else "-"
    return Result(items=[("Entries found", f"{len(found):,} of {total:,}"), ("Words in them", f"{words:,}"),
                         ("From", span),
                         ("Most used tags", ", ".join(f"#{t} ({c})" for t, c in top) if top else "none")],
                  columns=["Date", "Time", "Mood", "Tags", "Words", "Preview"],
                  rows=[[show_date(e["date"]), show_time(e["time"]) if e["time"] else "", e["mood"],
                         " ".join("#" + t for t in e["tags"]), word_count(e["text"]), preview(e, want)]
                        for e in found],
                  text="\n".join(parts), note=note)


def new_entry(v: dict, now: datetime) -> dict:
    today = now.date()
    body = long_text(v.get("entry"), "Entry", max_len=MAX_ENTRY)
    d = optional_date(v.get("date"), "Date", today)
    if d > today:
        fail(f"{show_date(d)} is in the future.")
    if clean(v.get("time")):
        t = parse_time(v.get("time"), "Time")
    else:
        t = now.time() if d == today else None
    tags = tags_of(v.get("tags"))
    return {"Date": show_date(d), "Time": show_time(t) if t else "", "Mood": mood_of(v.get("mood")),
            "Tags": ", ".join(tags), "Entry": body}  # append_rows guards every cell (cell_out)


def run(v: dict, now: datetime) -> Result:
    action = v.get("action") or SEARCH
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action != WRITE, what="journal")
    if action == WRITE:
        row = new_entry(v, now)
        add_checked(path, COLUMNS, row, load)
        entries = load(path)
        same_day = [e for e in entries if show_date(e["date"]) == row["Date"]]
        res = listing(same_day, len(entries), [], f"Saved your entry for {row['Date']}. Shown: every entry of that day.")
        return res
    entries = load(path)
    if not entries:
        fail(f"The journal {path.name} has no entries yet.")
    today = now.date()
    if action == ON_THIS_DAY:
        d = optional_date(v.get("date"), "Date", today)
        found = [e for e in entries if (e["date"].month, e["date"].day) == (d.month, d.day) and e["date"].year < d.year]
        title = (f"Entries written on {d.day} {d:%B} in earlier years." if found else
                 f"No entries were written on {d.day} {d:%B} in earlier years.")
        return listing(found, len(entries), [], title)
    want, avoid, tags = query(v.get("words"))
    start, end = date_range(v.get("from"), v.get("to"))
    mood = mood_of(v.get("mood"))
    found = [e for e in entries if in_range(e["date"], start, end) and (not mood or e["mood"] == mood)
             and matches(e, want, avoid, tags)]
    what = "every entry" if not (want or avoid or tags or mood or start or end) else "entries that match"
    return listing(found, len(entries), want, f"Showing {what}, newest first.")
