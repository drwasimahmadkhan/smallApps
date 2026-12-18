"""Bookmark Manager (desktop) core: links kept in a CSV bookmark book, with folders, tags and search.

Each link is one row (Added, Title, URL, Folder, Tags, Note, Entry); a change adds an "Updated" row and a
removal a "Removed" row, so the file is only ever added to and can be opened in Excel. Links are compared
without http/https, "www.", the case of the site name, a trailing "/" and the #part, so the same page is not
kept twice. Bookmarks exported from Chrome, Edge or Firefox (the Netscape bookmark HTML file) can be imported
with their folders, dates and tags, and the book can be exported in the same format to import into a browser.
Nothing is fetched from the internet: the app works offline and never opens the links itself.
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
    return t  # = + @ are fine (a note like +92 300 1234567): cell_out guards every cell on write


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
        if h is not None and len(r) > len(rows[h]):  # e.g. 8,400 typed without quotes: split into 8 and 400
            fail(f"Row {i + 1} of the book has {len(r)} values but the first row names only {len(rows[h])} columns. "
                 "A number with a comma, like 8,400, must be in quotes (\"8,400\") or written 8400; Excel's Save As "
                 "CSV does this by itself.")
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


import html
from datetime import timezone
from html.parser import HTMLParser
from urllib.parse import urlsplit

from smallapps_win.files import is_write_error, move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.spec import Result

COLUMNS = ["Added", "Title", "URL", "Folder", "Tags", "Note", "Entry"]
ADDED, UPDATED, REMOVED = "Added", "Updated", "Removed"
SEARCH, ADD, CHANGE, REMOVE, IMPORT, EXPORT = ("Search or list links", "Add a link", "Change a link",
                                               "Remove a link", "Import a browser bookmarks file",
                                               "Export to a browser bookmarks file")
ACTIONS = [SEARCH, ADD, CHANGE, REMOVE, IMPORT, EXPORT]
HTML_TYPES = [("Bookmarks file", "*.html *.htm"), ("All files", "*.*")]
MAX_URL = 2000
MAX_IMPORT = 20000
MAX_HTML = 30 * 1024 * 1024


def url_of(value) -> str:
    """A web address as it will be kept: 'example.com/a' -> 'https://example.com/a'."""
    u = clean(value)
    if not u:
        fail("Type or paste the link (web address).")
    if " " in u:
        fail("A link cannot contain spaces. Paste the address from the browser's address bar.")
    if len(u) > MAX_URL:
        fail(f"The link is too long (at most {MAX_URL} characters).")
    if not re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", u) or re.match(r"(?:[^:/]+\.[^:/]+|localhost):\d+", u, re.I):
        u = "https://" + u
    try:
        parts = urlsplit(u)
        port = parts.port
    except ValueError:
        fail(f"\"{clean(value)}\" is not a valid web address.")
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https", "ftp", "file"):
        fail(f"Only web links (http, https, ftp or file) can be kept, not \"{scheme}:\" links.")
    host = parts.hostname or ""
    if scheme != "file" and not (host == "localhost" or re.fullmatch(r"[\w-]+(\.[\w-]+)+", host)):
        fail(f"\"{clean(value)}\" is not a web address (it needs a site name like example.com).")
    if port is not None and not 0 < port < 65536:
        fail("The port number in the link is not valid.")
    return u


def url_key(u: str) -> str:
    """How links are compared for duplicates: http/https, www., case of the site name, a trailing / and the
    #part do not matter."""
    p = urlsplit(u)
    host = (p.hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    port = f":{p.port}" if p.port and p.port not in (80, 443) else ""
    path = p.path.rstrip("/")
    return f"{host}{port}{path}" + (f"?{p.query}" if p.query else "") if p.scheme.lower() != "file" else u.lower()


def folder_of(value) -> str:
    parts = [text(x, "Folder", max_len=60) for x in re.split(r"\s*[/\\>]\s*", clean(value)) if x.strip()]
    if len(parts) > 8:
        fail("Folders can be at most 8 levels deep.")
    return "/".join(parts)


def tags_of(value) -> list[str]:
    out, seen = [], set()
    for t in re.split(r"[,\s]+", clean(value)):
        t = t.lstrip("#")
        if not t:
            continue
        if not re.fullmatch(r"[^\W_][\w.-]{0,29}", t):
            fail(f"Tag \"{t}\" should be one word of letters, digits, . or - (at most 30 characters).")
        if key(t) not in seen:
            seen.add(key(t))
            out.append(t)
    if len(out) > 15:
        fail("Use at most 15 tags on one link.")
    return out


def default_title(u: str) -> str:
    p = urlsplit(u)
    host = (p.hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    tail = p.path.rstrip("/").rsplit("/", 1)[-1]
    return (host + (" - " + tail if tail else ""))[:200] or u[:200]


def load(path: Path) -> dict[str, dict]:
    links: dict[str, dict] = {}
    for n, e in read_book(path, COLUMNS):
        d = at_row(n, parse_date, e["Added"], "Added")
        u = at_row(n, url_of, e["URL"])
        k = url_key(u)
        entry = key(e["Entry"])
        if entry == key(REMOVED):
            if k not in links:
                fail(f"Row {n} of the book: removes {u}, which is not in the book.")
            del links[k]
            continue
        rec = {"row": n, "added": d, "url": u, "title": at_row(n, text, e["Title"], "Title", max_len=200),
               "folder": at_row(n, folder_of, e["Folder"]), "tags": at_row(n, tags_of, e["Tags"]),
               "note": e["Note"]}
        if entry == key(ADDED):
            if k in links:
                fail(f"Row {n} of the book: {u} is already in the book (row {links[k]['row']}).")
            links[k] = rec
        elif entry == key(UPDATED):
            if k not in links:
                fail(f"Row {n} of the book: changes {u}, which is not in the book.")
            rec["added"] = links[k]["added"]
            links[k] = rec
        else:
            fail(f"Row {n} of the book: Entry should be {ADDED}, {UPDATED} or {REMOVED}.")
    return links


def row_of(rec: dict, entry: str) -> dict:
    return {"Added": show_date(rec["added"]), "Title": rec["title"], "URL": rec["url"], "Folder": rec["folder"],
            "Tags": ", ".join(rec["tags"]), "Note": rec["note"], "Entry": entry}


def pick(links: dict, v: dict) -> str:
    """The key of the link named by URL (or, failing that, by its exact title)."""
    if clean(v.get("url")):
        k = url_key(url_of(v.get("url")))
        if k not in links:
            fail(f"{clean(v.get('url'))} is not in the book.")
        return k
    t = key(v.get("title"))
    if not t:
        fail("Paste the link's address (or type its exact title).")
    hits = [k for k, r in links.items() if key(r["title"]) == t]
    if not hits:
        find_name(v.get("title"), {key(r["title"]): r["title"] for r in links.values()}, "link titled")
    if len(hits) > 1:
        fail(f"{len(hits)} links have the title \"{clean(v.get('title'))}\". Paste the address of the one you mean.")
    return hits[0]


class _Netscape(HTMLParser):
    """Reads the bookmarks file that Chrome, Edge and Firefox export (the 'Netscape bookmark file')."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.pending: str | None = None
        self.in_h3 = self.in_a = False
        self.h3 = ""
        self.cur: dict | None = None
        self.found: list[dict] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h3":
            self.in_h3, self.h3 = True, ""
        elif tag == "dl":
            self.stack.append(self.pending or "")
            self.pending = None
        elif tag == "a":
            self.in_a = True
            self.cur = {"href": a.get("href") or "", "add_date": a.get("add_date") or "", "tags": a.get("tags") or "",
                        "title": "", "folder": "/".join(x for x in self.stack if x)}

    def handle_endtag(self, tag):
        if tag == "h3":
            self.in_h3, self.pending = False, " ".join(self.h3.split())
        elif tag == "dl" and self.stack:
            self.stack.pop()
        elif tag == "a" and self.cur is not None:
            self.found.append(self.cur)
            self.cur, self.in_a = None, False

    def handle_data(self, data):
        if self.in_h3:
            self.h3 += data
        elif self.in_a and self.cur is not None:
            self.cur["title"] += data


def import_rows(src: Path, links: dict, today: date) -> tuple[list[dict], dict]:
    try:
        if src.stat().st_size > MAX_HTML:
            fail(f"{src.name} is too large to be a bookmarks file.")
        raw = src.read_bytes()
    except OSError as e:
        fail(f"{src.name} could not be read ({e.strerror or e}).")
    body = raw.decode("utf-8-sig", errors="replace")
    if "<a" not in body.lower() and "<A" not in body:
        fail(f"{src.name} has no links in it. In the browser use Bookmarks > Export bookmarks to make the file.")
    p = _Netscape()
    p.feed(body)
    p.close()
    rows, seen = [], set(links)
    counts = {"found": len(p.found), "added": 0, "already": 0, "skipped": 0}
    for b in p.found:
        try:
            u = url_of(b["href"])
        except InputError:
            counts["skipped"] += 1        # javascript: bookmarklets, browser pages, broken links
            continue
        k = url_key(u)
        if k in seen:
            counts["already"] += 1
            continue
        seen.add(k)
        title = clean(html.unescape(b["title"]))[:200] or default_title(u)  # "@ali on X" stays as it is
        try:
            folder = folder_of("/".join(x.strip()[:60] for x in b["folder"].split("/")[:8]))
        except InputError:
            folder = ""
        try:
            tags = tags_of(b["tags"])
        except InputError:
            tags = []
        try:
            added = datetime.fromtimestamp(int(b["add_date"][:10]), timezone.utc).date() \
                if b["add_date"].isdigit() else today
        except (ValueError, OverflowError, OSError):
            added = today
        if not 1990 <= added.year <= 2100 or added > today:
            added = today
        rows.append(row_of({"added": added, "title": title, "url": u, "folder": folder, "tags": tags, "note": ""},
                           ADDED))
        counts["added"] += 1
        if counts["added"] > MAX_IMPORT:
            fail(f"The file has more than {MAX_IMPORT:,} new links. Import it in parts.")
    return rows, counts


def export(links: dict, out: Path) -> int:
    tree: dict = {"": [], "sub": {}}
    for r in sorted(links.values(), key=lambda r: (key(r["folder"]), key(r["title"]))):
        node = tree
        for part in [x for x in r["folder"].split("/") if x]:
            node = node["sub"].setdefault(part, {"": [], "sub": {}})
        node[""].append(r)
    lines = ["<!DOCTYPE NETSCAPE-Bookmark-file-1>",
             "<META HTTP-EQUIV=\"Content-Type\" CONTENT=\"text/html; charset=UTF-8\">",
             "<TITLE>Bookmarks</TITLE>", "<H1>Bookmarks</H1>", "<DL><p>"]

    def walk(node, depth):
        pad = "    " * depth
        for name, sub in node["sub"].items():
            lines.append(f"{pad}<DT><H3>{html.escape(name)}</H3>")
            lines.append(f"{pad}<DL><p>")
            walk(sub, depth + 1)
            lines.append(f"{pad}</DL><p>")
        for r in node[""]:
            stamp = int(datetime(r["added"].year, r["added"].month, r["added"].day, tzinfo=timezone.utc).timestamp())
            tags = f' TAGS="{html.escape(",".join(r["tags"]))}"' if r["tags"] else ""
            lines.append(f'{pad}<DT><A HREF="{html.escape(r["url"])}" ADD_DATE="{max(stamp, 0)}"{tags}>'
                         f'{html.escape(r["title"])}</A>')
    walk(tree, 1)
    lines.append("</DL><p>")
    data = ("\r\n".join(lines) + "\r\n").encode("utf-8")
    tmp = unique_path(out.with_name(out.name + ".part"))  # a failed write (disk full) leaves no half file
    try:
        tmp.write_bytes(data)
        move_no_replace(tmp, out)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {out.name} appeared while the bookmarks were being written, so it was left as it is. "
             "Run again.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(out, e) if is_write_error(e) else f"Could not write {out.name} ({e}).")
    return len(links)


def search(links: dict, v: dict, note: str) -> Result:
    terms, tags = [], []
    for w in clean(v.get("words")).casefold().split():
        (tags if w.startswith("#") and len(w) > 1 else terms).append(w.lstrip("#") if w.startswith("#") else w)
    folder = folder_of(v.get("folder")) if clean(v.get("folder")) and v.get("action") == SEARCH else ""
    fk = key(folder)
    found = []
    for r in links.values():
        hay = " ".join([r["title"], r["url"], r["folder"], " ".join(r["tags"]), r["note"]]).casefold()
        if fk and not (key(r["folder"]) == fk or key(r["folder"]).startswith(fk + "/")):
            continue
        if all(t in hay for t in terms) and all(t in {key(x) for x in r["tags"]} for t in tags):
            found.append(r)
    found.sort(key=lambda r: (key(r["folder"]), key(r["title"])))
    folders: dict[str, int] = {}
    for r in links.values():
        top = r["folder"].split("/")[0] or "(no folder)"
        folders[top] = folders.get(top, 0) + 1
    biggest = sorted(folders.items(), key=lambda x: (-x[1], key(x[0])))[:3]
    return Result(items=[("Links found", f"{len(found):,} of {len(links):,}"),
                         ("Folders", str(len({r['folder'] for r in links.values()}))),
                         ("Biggest folders", ", ".join(f"{f} ({c})" for f, c in biggest) or "none"),
                         ("Newest link", max(links.values(), key=lambda r: (r["added"], r["row"]))["title"]
                          if links else "none")],
                  columns=["Title", "URL", "Folder", "Tags", "Added", "Note"],
                  rows=[[r["title"], r["url"], r["folder"], " ".join("#" + t for t in r["tags"]), show_date(r["added"]),
                         r["note"]] for r in found], note=note)


def run(v: dict, today: date) -> Result:
    action = v.get("action") or SEARCH
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = book_path(v.get("book"), must_exist=action not in (ADD, IMPORT), what="bookmark book")
    links = load(path)
    note = "Links are compared without http/https, www. or a trailing /, so the same page is never kept twice."
    if action == ADD:
        u = url_of(v.get("url"))
        k = url_key(u)
        if k in links:
            fail(f"This link is already in the book as \"{links[k]['title']}\" ({links[k]['folder'] or 'no folder'}).")
        rec = {"added": today, "url": u, "title": text(v.get("title"), "Title", required=False, max_len=200)
               or default_title(u), "folder": folder_of(v.get("folder")), "tags": tags_of(v.get("tags")),
               "note": text(v.get("note"), "Note", required=False, max_len=300)}
        add_checked(path, COLUMNS, row_of(rec, ADDED), load)
        note = f"Added \"{rec['title']}\". " + note
    elif action == CHANGE:
        k = pick(links, v)
        old = links[k]
        rec = {**old, "title": text(v.get("title"), "Title", required=False, max_len=200) or old["title"],
               "folder": folder_of(v.get("folder")) if clean(v.get("folder")) else old["folder"],
               "tags": tags_of(v.get("tags")) if clean(v.get("tags")) else old["tags"],
               "note": text(v.get("note"), "Note", required=False, max_len=300) or old["note"]}
        if rec == old:
            fail("Type the new title, folder, tags or note to change (empty boxes keep what is there).")
        add_checked(path, COLUMNS, row_of(rec, UPDATED), load)
        note = f"Changed \"{rec['title']}\". " + note
    elif action == REMOVE:
        k = pick(links, v)
        add_checked(path, COLUMNS, {**row_of(links[k], REMOVED), "Added": show_date(today)}, load)
        note = f"Removed \"{links[k]['title']}\" (the old row stays in the file as history). " + note
    elif action == IMPORT:
        src = Path(clean(v.get("import_file")).strip('"'))
        if not clean(v.get("import_file")) or not src.is_file():
            fail("Choose the bookmarks .html file exported from your browser.")
        rows, c = import_rows(src, links, today)
        if rows:
            add_checked(path, COLUMNS, rows, load, refuse_duplicate=False)
        note = (f"Imported {c['added']:,} of {c['found']:,} links; {c['already']:,} were already in the book and "
                f"{c['skipped']:,} were not web links (such as javascript: bookmarklets). ") + note
    elif action == EXPORT:
        if not links:
            fail("The book has no links to export.")
        raw = clean(v.get("export_file")).strip('"')
        out = Path(raw) if raw else path.with_name(path.stem + " bookmarks.html")
        if out.suffix.lower() not in (".html", ".htm"):
            out = out.with_name(out.name + ".html")
        if not out.parent.is_dir():
            fail(f"Folder not found: {out.parent}")
        out = unique_path(out)
        n = export(links, out)
        note = f"Wrote {n:,} links to {out}. In the browser use Bookmarks > Import bookmarks (HTML file). " + note
    links = load(path)
    if not links:
        fail(f"The bookmark book {path.name} has no links yet.")
    return search(links, v if action == SEARCH else {}, note)
