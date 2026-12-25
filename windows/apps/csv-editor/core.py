"""CSV Editor core: read a CSV exactly as written, apply edit commands, write it back the same way."""
from __future__ import annotations

import codecs
import csv
import io
import math
import re
import shutil
from pathlib import Path

from smallapps_win.spec import fail

MAX_MB = 50
MAX_COMMANDS = 500


class Table:
    def __init__(self, header: list[str], rows: list[list[str]], delimiter=",", encoding="utf-8", newline="\r\n",
                 has_header=True, padded=0):
        self.header, self.rows = header, rows
        self.delimiter, self.encoding, self.newline = delimiter, encoding, newline
        self.has_header, self.padded = has_header, padded


def decode(raw: bytes) -> tuple[str, str]:
    if raw.startswith(codecs.BOM_UTF8):
        return raw[3:].decode("utf-8"), "utf-8-sig"
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16"), "utf-16"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace"), "cp1252"


def sniff_delimiter(text: str) -> str:
    sample = text[:65536]
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        first = sample.split("\n", 1)[0]
        counts = {d: first.count(d) for d in ",;\t|"}
        best = max(counts, key=counts.get)
        return best if counts[best] else ","


def parse(text: str, delimiter: str | None = None, has_header: bool = True) -> Table:
    if not text.strip():
        fail("The file is empty, so there is nothing to edit.")
    d = delimiter or sniff_delimiter(text)
    try:
        rows = [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=d)]
    except csv.Error as e:
        fail(f"The file is not readable as CSV: {e}")
    while rows and not any(c.strip() for c in rows[-1]):
        rows.pop()  # trailing blank lines
    width = max(len(r) for r in rows)
    padded = 0
    for r in rows:
        if len(r) < width:
            r.extend([""] * (width - len(r)))
            padded += 1
    if has_header:
        header = rows.pop(0)  # kept exactly as written, so saving changes nothing you did not edit
    else:
        header = [f"Column {i}" for i in range(1, width + 1)]
    newline = "\r\n" if "\r\n" in text[:65536] or "\n" not in text[:65536] else "\n"
    return Table(header, rows, d, "utf-8", newline, has_header, padded)


def load(path: Path, delimiter: str | None = None, has_header: bool = True) -> Table:
    if not path.is_file():
        fail(f"File not found: {path}")
    if path.stat().st_size > MAX_MB * 1024 * 1024:
        fail(f"{path.name} is bigger than {MAX_MB} MB. Split it first (CSV Splitter) and edit the parts.")
    try:
        raw = path.read_bytes()
    except OSError as e:
        fail(f"Could not read {path.name}: {e.strerror or e}")
    text, enc = decode(raw)
    t = parse(text, delimiter, has_header)
    t.encoding = enc
    return t


# ---------- commands ----------

def _col(t: Table, name: str, no: int) -> int:
    n = name.strip().strip('"').strip()
    if not n:
        fail(f"Command {no}: name a column.")
    for i, h in enumerate(t.header):
        if h.strip() == n:
            return i
    for i, h in enumerate(t.header):
        if h.strip().lower() == n.lower():
            return i
    if re.fullmatch(r"#?\d+", n):
        i = int(n.lstrip("#"))
        if 1 <= i <= len(t.header):
            return i - 1
        fail(f"Command {no}: there is no column {i}; the table has {len(t.header)}.")
    fail(f'Command {no}: there is no column "{n}". Columns: {", ".join(display_names(t.header)[:12])}'
         + (" …" if len(t.header) > 12 else ""))


def display_names(header: list[str]) -> list[str]:
    """Names for the grid: a blank heading shows as 'Column 3', and a repeated one as 'Name (2)'."""
    out, seen = [], set()
    for i, h in enumerate(header, 1):
        name = h.strip() or f"Column {i}"
        base, n = name, 2
        while name.lower() in seen or name == "#":
            name, n = f"{base} ({n})", n + 1
        seen.add(name.lower())
        out.append(name)
    return out


def _row(t: Table, text: str, no: int) -> int:
    if not re.fullmatch(r"\s*\d+\s*", text):
        fail(f'Command {no}: "{text.strip()}" is not a row number.')
    r = int(text)
    if not 1 <= r <= len(t.rows):
        fail(f"Command {no}: there is no row {r}; the table has {len(t.rows)} row(s).")
    return r - 1


def _value(text: str) -> str:
    v = text.strip()
    if len(v) >= 2 and v[0] == v[-1] == '"':
        return v[1:-1].replace('""', '"')
    return v


def _rows_list(t: Table, spec: str, no: int) -> set[int]:
    out: set[int] = set()
    for part in re.split(r"\s*,\s*", spec.strip()):
        m = re.fullmatch(r"(\d+)\s*-\s*(\d+)|(\d+)", part)
        if not m:
            fail(f'Command {no}: "{part}" is not a row or range like 3-7.')
        a, b = (int(m.group(1)), int(m.group(2))) if m.group(1) else (int(m.group(3)),) * 2
        if a > b or a < 1 or b > len(t.rows):
            fail(f"Command {no}: rows {part} are outside 1 to {len(t.rows)}.")
        out.update(range(a - 1, b))
    return out


def _number(s: str):
    try:
        x = float(s.replace(",", "").strip())
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def _no_number(s: str) -> bool:
    """A blank cell, or NaN as other programs write a missing number."""
    return s.strip().casefold() in ("", "nan")


QUOTED = r'"((?:[^"]|"")*)"'
COMMANDS = [
    ("set", re.compile(r"set\s+(\d+)\s+(.+?)\s*=(.*)", re.I | re.S)),
    ("delete_where_empty", re.compile(r"delete\s+rows?\s+where\s+(.+?)\s+is\s+empty", re.I)),
    ("delete_where", re.compile(r"delete\s+rows?\s+where\s+(.+?)\s*=(.*)", re.I)),
    ("delete_rows", re.compile(r"delete\s+rows?\s+([\d,\s\-]+)", re.I)),
    ("add_row", re.compile(r"add\s+row\s*(.*)", re.I)),
    ("delete_column", re.compile(r"delete\s+column\s+(.+)", re.I)),
    ("rename_column", re.compile(r"rename\s+column\s+(.+?)\s+to\s+(.+)", re.I)),
    ("add_column", re.compile(r"add\s+column\s+([^=]+?)\s*(?:=(.*))?", re.I)),
    ("sort", re.compile(r"sort\s+by\s+(.+?)(?:\s+(asc|desc)(?:ending)?)?", re.I)),
    ("replace", re.compile(r"replace\s+" + QUOTED + r"\s+with\s+" + QUOTED + r"(?:\s+in\s+(.+))?", re.I)),
]
HELP = ("set 3 Price = 250 · add row a, b, c · delete row 4 · delete rows 2-5, 9 · delete rows where City = Quetta · "
        "delete rows where Phone is empty · add column Status = new · delete column Notes · "
        "rename column Qty to Quantity · sort by Price desc · replace \"Lhr\" with \"Lahore\" in City")


def apply(t: Table, commands: str) -> list[str]:
    """Run the commands in order (row numbers refer to the table as it is at that moment). Returns what changed."""
    done: list[str] = []
    lines = [(i, ln.strip()) for i, ln in enumerate((commands or "").splitlines(), 1)
             if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) > MAX_COMMANDS:
        fail(f"Enter at most {MAX_COMMANDS} commands at a time.")
    for no, line in lines:
        for name, rx in COMMANDS:
            m = rx.fullmatch(line)
            if m:
                done.append(globals()["_do_" + name](t, m, no))
                break
        else:
            fail(f'Command {no} is not understood: "{line[:60]}". Commands look like: {HELP}')
    return done


def _do_set(t, m, no):
    r, c = _row(t, m.group(1), no), _col(t, m.group(2), no)
    old, t.rows[r][c] = t.rows[r][c], _value(m.group(3))
    return f"Row {r + 1} {t.header[c]}: {old!r} -> {t.rows[r][c]!r}"


def _do_delete_rows(t, m, no):
    gone = _rows_list(t, m.group(1), no)
    t.rows = [row for i, row in enumerate(t.rows) if i not in gone]
    return f"Deleted {len(gone)} row(s)"


def _do_delete_where(t, m, no):
    c, val = _col(t, m.group(1), no), _value(m.group(2)).casefold()
    before = len(t.rows)
    t.rows = [row for row in t.rows if row[c].strip().casefold() != val]
    return f"Deleted {before - len(t.rows)} row(s) where {t.header[c]} = {_value(m.group(2))!r}"


def _do_delete_where_empty(t, m, no):
    c = _col(t, m.group(1), no)
    before = len(t.rows)
    t.rows = [row for row in t.rows if row[c].strip()]
    return f"Deleted {before - len(t.rows)} row(s) where {t.header[c]} is empty"


def _do_add_row(t, m, no):
    vals = next(csv.reader([m.group(1)], skipinitialspace=True), []) if m.group(1).strip() else []
    if len(vals) > len(t.header):
        fail(f"Command {no}: the new row has {len(vals)} values but the table has {len(t.header)} columns.")
    t.rows.append(vals + [""] * (len(t.header) - len(vals)))
    return f"Added row {len(t.rows)}"


def _do_delete_column(t, m, no):
    c = _col(t, m.group(1), no)
    if len(t.header) == 1:
        fail(f"Command {no}: the table must keep at least one column.")
    name = t.header.pop(c)
    for row in t.rows:
        del row[c]
    return f"Deleted column {name}"


def _do_rename_column(t, m, no):
    c, new = _col(t, m.group(1), no), _value(m.group(2))
    if not new:
        fail(f"Command {no}: give the new column name.")
    if any(h.strip().lower() == new.lower() for i, h in enumerate(t.header) if i != c):
        fail(f'Command {no}: there is already a column "{new}".')
    old, t.header[c] = t.header[c], new
    return f"Renamed column {old} to {new}"


def _do_add_column(t, m, no):
    name, val = _value(m.group(1)), _value(m.group(2) or "")
    if not name:
        fail(f"Command {no}: give the new column a name.")
    if any(h.strip().lower() == name.lower() for h in t.header):
        fail(f'Command {no}: there is already a column "{name}".')
    t.header.append(name)
    for row in t.rows:
        row.append(val)
    return f"Added column {name}"


def _do_sort(t, m, no):
    c, desc = _col(t, m.group(1), no), (m.group(2) or "").lower() == "desc"
    vals = [row[c].strip() for row in t.rows if not _no_number(row[c])]
    numeric = bool(vals) and all(_number(v) is not None for v in vals)
    last = _no_number if numeric else (lambda s: not s.strip())
    filled = [row for row in t.rows if not last(row[c])]
    empty = [row for row in t.rows if last(row[c])]
    key = (lambda row: _number(row[c])) if numeric else (lambda row: row[c].strip().casefold())
    t.rows = sorted(filled, key=key, reverse=desc) + empty  # blanks always last; sort is stable
    return f"Sorted by {t.header[c]} ({'numbers' if numeric else 'text'}, {'largest' if desc else 'smallest'} first)"


def _do_replace(t, m, no):
    old, new = m.group(1).replace('""', '"'), m.group(2).replace('""', '"')
    if not old:
        fail(f"Command {no}: the text to replace is empty.")
    cols = range(len(t.header)) if not m.group(3) or m.group(3).strip().lower() == "all" else [_col(t, m.group(3), no)]
    cells = 0
    for row in t.rows:
        for c in cols:
            if old in row[c]:
                row[c] = row[c].replace(old, new)
                cells += 1
    return f"Replaced {old!r} with {new!r} in {cells} cell(s)"


# ---------- saving ----------

def write(t: Table, path: Path) -> str:
    """Write with the file's own delimiter, line ending and encoding. Returns the encoding used."""
    buf = io.StringIO(newline="")
    w = csv.writer(buf, delimiter=t.delimiter, lineterminator=t.newline)
    if t.has_header:
        w.writerow(t.header)
    w.writerows(t.rows)
    text, enc = buf.getvalue(), t.encoding
    try:
        data = text.encode(enc)
    except UnicodeEncodeError:
        enc = "utf-8-sig"  # e.g. Urdu typed into an old ANSI file
        data = text.encode(enc)
    try:
        path.write_bytes(data)
    except OSError as e:
        fail(f"Could not save {path.name}: {e.strerror or e}")
    return enc


def backup(path: Path) -> Path:
    bak = path.with_name(path.name + ".bak")
    n = 2
    while bak.exists():
        bak = path.with_name(f"{path.name}.{n}.bak")
        n += 1
    shutil.copy2(path, bak)
    return bak
