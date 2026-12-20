"""Text Expander core: a book of abbreviations (";addr" -> your full address) and a box that expands them.

The snippets are kept in a CSV file the user chooses (Abbreviation, Expansion, Added), which also opens in
Excel. Rows are only ever added to the end: changing a snippet adds a new row (the last row for an
abbreviation counts) and removing one adds a row with an empty expansion. Expansions may have several
lines and these fill-ins: {date} 17-12-2026, {time} 15:30, {day} Thursday, {month} December, {year} 2026
(write {{ and }} for real braces).

An abbreviation is expanded only when it stands as a word of its own (after a space or at the start, and
followed by a space, a line end or punctuation), and only with exactly the same capitals, so "brb" inside
"brbx" or "BRB" is left alone.

Honest limit: expanding while you type in every other program would need a system-wide keyboard hook, which
this app does not install. Type or paste text here and the expanded text is put on the clipboard to paste.
"""
from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from pathlib import Path

from smallapps_win.files import csv_safe_cell
from smallapps_win.spec import InputError, Result, fail

COLUMNS = ["Abbreviation", "Expansion", "Added"]
EXPAND, ADD, REMOVE, LIST = "Expand text", "Add or change a snippet", "Remove a snippet", "List snippets"
ACTIONS = [EXPAND, ADD, REMOVE, LIST]
MAX_FILE = 10 * 1024 * 1024
MAX_EXPANSION = 5000
MAX_TEXT = 100_000
MAX_SNIPPETS = 5000
CSV_TYPES = [("CSV book", "*.csv"), ("All files", "*.*")]
_ABBR = re.compile(r"[^\s{}]{2,30}")
_END = r"(?=$|[\s.,!?:;)\]\"'])"


# ---------- the snippet book ----------

def book_path(value, *, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the snippet book (a .csv file; type a new name to start a new book).")
    p = Path(t)
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the snippet book a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a snippet book.")
    if must_exist and not p.is_file():
        fail(f"There is no snippet book at {p} yet. Add the first snippet to start it.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def _unsafe(text: str) -> str:
    """Undo csv_safe_cell: "'=SUM(A1)" was written for "=SUM(A1)"."""
    return text[1:] if text[:1] == "'" and text[1:2] in ("=", "+", "-", "@", "\t", "\r") else text


def read_book(path: Path) -> dict[str, str]:
    """{abbreviation: expansion} as the book stands now (later rows win, removed ones left out)."""
    if not path.is_file():
        return {}
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path.name} is too large to be a snippet book.")
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    if raw[:2] == b"PK":
        fail(f"{path.name} is really an Excel file. In Excel use Save As, CSV UTF-8.")
    try:
        body = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        body = raw.decode("cp1252", errors="replace")
    rows = list(csv.reader(io.StringIO(body, newline="")))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        return {}
    head = [c.strip().lower() for c in rows[0]]
    if "abbreviation" not in head or "expansion" not in head:
        fail(f"{path.name} is not a snippet book: its first row should be {', '.join(COLUMNS)}.")
    ia, ie = head.index("abbreviation"), head.index("expansion")
    book: dict[str, str] = {}
    for n, r in enumerate(rows[1:], 2):
        a = _unsafe(r[ia].strip()) if ia < len(r) else ""
        e = _unsafe(r[ie]) if ie < len(r) else ""
        if not a:
            continue
        if not _ABBR.fullmatch(a):
            fail(f"Row {n} of {path.name}: \"{a}\" is not a valid abbreviation (2-30 characters, no spaces).")
        if e.strip():
            book[a] = e.replace("\r\n", "\n")
        else:
            book.pop(a, None)
    return book


def append(path: Path, row: list[str]) -> None:
    """Add one row at the end (the file is created with a header if new), then read the book back; if that
    fails the file is put back exactly as it was."""
    existed = path.exists()
    size = path.stat().st_size if existed else 0
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    if not existed:
        w.writerow(COLUMNS)
    w.writerow([csv_safe_cell(c) for c in row])
    try:
        if existed:
            with open(path, "rb") as f:
                f.seek(max(0, size - 1))
                last = f.read(1)
            data = ("\r\n" if size and last not in (b"\n", b"\r") else "") + buf.getvalue()
            with open(path, "ab") as f:
                f.write(data.encode("utf-8"))
        else:
            with open(path, "x", encoding="utf-8-sig", newline="") as f:
                f.write(buf.getvalue())
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except FileExistsError:
        fail(f"{path.name} was created by another program just now. Try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")
    try:
        read_book(path)
    except InputError as e:
        try:
            if existed:
                with open(path, "r+b") as f:
                    f.truncate(size)
            else:
                path.unlink()
        except OSError:
            pass
        fail(f"The snippet was not added, because the book would then be unreadable: {e}")


# ---------- snippets ----------

def abbreviation(value) -> str:
    t = str(value or "").strip()
    if not t:
        fail("Type the abbreviation, like ;addr or /sig.")
    if not _ABBR.fullmatch(t):
        fail(f"\"{t}\" cannot be an abbreviation: use 2 to 30 characters with no spaces or braces, like ;addr.")
    return t


def expansion(value) -> str:
    t = str(value or "").replace("\r\n", "\n").strip("\n")
    if not t.strip():
        fail("Type the text the abbreviation should become.")
    if len(t) > MAX_EXPANSION:
        fail(f"An expansion can have at most {MAX_EXPANSION:,} characters.")
    fill(t, datetime(2000, 1, 1))   # check the {fill-ins} now, not when it is used
    return t


FILLS = {"date": lambda d: f"{d:%d-%m-%Y}", "time": lambda d: f"{d:%H:%M}", "day": lambda d: f"{d:%A}",
         "month": lambda d: f"{d:%B}", "year": lambda d: f"{d:%Y}"}


def fill(text: str, now: datetime) -> str:
    def rep(m):
        if m[0] in ("{{", "}}"):
            return m[0][0]
        name = m[1].lower()
        if name not in FILLS:
            fail(f"{{{m[1]}}} is not a fill-in. Use {{date}}, {{time}}, {{day}}, {{month}} or {{year}}, "
                 "or {{ and }} for braces.")
        return FILLS[name](now)
    left = re.sub(r"\{\{|\}\}|\{[^{}]*\}", "", text)
    if "{" in left or "}" in left:
        fail("A { or } has no partner. Write {{ or }} for a real brace.")
    return re.sub(r"\{\{|\}\}|\{([^{}]*)\}", rep, text)


def expand_text(text: str, book: dict[str, str], now: datetime) -> tuple[str, list[list]]:
    """Replace every abbreviation that stands as a word; longest abbreviations are tried first so ';ad'
    never eats the start of ';addr'."""
    if not book:
        return text, []
    used: dict[str, int] = {}
    keys = sorted(book, key=len, reverse=True)
    pattern = re.compile(r"(?<!\S)(" + "|".join(re.escape(k) for k in keys) + r")" + _END)

    def rep(m):
        used[m[1]] = used.get(m[1], 0) + 1
        return fill(book[m[1]], now)
    out = pattern.sub(rep, text)
    return out, [[k, n, book[k].split("\n")[0][:60]] for k, n in used.items()]


def run(v: dict, now: datetime) -> Result:
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    if action == EXPAND:
        path = book_path(v.get("book"), must_exist=True)
        text = str(v.get("text") or "").replace("\r\n", "\n")
        if not text.strip():
            fail("Type or paste the text with abbreviations in it.")
        if len(text) > MAX_TEXT:
            fail(f"The text is too long (at most {MAX_TEXT:,} characters).")
        book = read_book(path)
        if not book:
            fail("The snippet book has no snippets yet. Add one first.")
        out, used = expand_text(text, book, now)
        res = Result(items=[("Abbreviations expanded", str(sum(n for _, n, _ in used))),
                            ("Characters", f"{len(text):,} -> {len(out):,}"), ("Snippets in the book", str(len(book)))],
                     text=out, columns=["Abbreviation", "Times", "Becomes"] if used else [], rows=used,
                     note="" if used else "No abbreviation stood as a word of its own in this text "
                                          "(they must match exactly, capitals included).")
        res.expanded = out
        return res
    path = book_path(v.get("book"), must_exist=action in (REMOVE, LIST))
    book = read_book(path)
    if action == ADD:
        a, e = abbreviation(v.get("abbr")), expansion(v.get("expansion"))
        if book.get(a) == e:
            fail(f"{a} already expands to exactly that text.")
        if a not in book and len(book) >= MAX_SNIPPETS:
            fail(f"The book already has {MAX_SNIPPETS:,} snippets.")
        clash = [k for k in book if k != a and (k.startswith(a) or a.startswith(k))]
        append(path, [a, e, f"{now:%d-%m-%Y %H:%M}"])
        items = [("Snippet", a), ("Was", "new" if a not in book else "changed"),
                 ("Becomes (now)", fill(e, now).split("\n")[0][:80])]
        note = "Saved at the end of the book."
        if clash:
            note += f" Similar abbreviations: {', '.join(clash[:5])} (each still works on its own)."
        return Result(items=items, note=note)
    if action == REMOVE:
        a = abbreviation(v.get("abbr"))
        if a not in book:
            close = [k for k in book if k.lower() == a.lower()]
            fail(f"There is no snippet {a} in this book." + (f" Did you mean {close[0]}?" if close else ""))
        append(path, [a, "", f"{now:%d-%m-%Y %H:%M}"])
        return Result(items=[("Removed", a), ("Snippets left", str(len(book) - 1))],
                      note="A row with an empty expansion was added; the old rows stay in the file.")
    rows = [[k, book[k].replace("\n", " ⏎ ")[:200], len(book[k])] for k in sorted(book, key=str.lower)]
    return Result(items=[("Snippets", str(len(rows))), ("Book", str(path))],
                  columns=["Abbreviation", "Expansion", "Characters"], rows=rows,
                  note="Fill-ins {date}, {time}, {day}, {month} and {year} are filled in when the text is expanded.")
