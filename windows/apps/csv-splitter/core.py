"""CSV Splitter core: split a CSV into parts by row count, into N equal files, or by the value of a column.

Reads the file as a stream (so big files are fine), keeps quoted line breaks inside a row, keeps the
delimiter and repeats the header in every part."""
from __future__ import annotations

import codecs
import csv
import re
import shutil
from pathlib import Path

from smallapps_win.spec import InputError, fail

MODES = ["Rows per file", "Number of files", "One file per value in a column"]
DELIMS = [",", ";", "\t", "|"]
MAX_PARTS = 1000
MAX_OPEN = 64
MAX_ROWS_PER_FILE = 100_000_000
BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
csv.field_size_limit(16 * 1024 * 1024)


def detect_encoding(path: Path) -> str:
    """Python codec name: utf-8-sig / utf-16 by BOM, utf-8 if the whole file is valid UTF-8, else cp1252."""
    with open(path, "rb") as f:
        head = f.read(4)
        if head.startswith(codecs.BOM_UTF8):
            return "utf-8-sig"
        if head.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
            return "utf-32"
        if head.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            return "utf-16"
        f.seek(0)
        dec = codecs.getincrementaldecoder("utf-8")()
        try:
            while True:
                block = f.read(1 << 20)
                if not block:
                    dec.decode(b"", final=True)
                    return "utf-8"
                if b"\0" in block:
                    fail(f"{path.name} is not a text CSV file (it looks like an Excel .xlsx or other binary file).")
                dec.decode(block)
        except UnicodeDecodeError:
            return "cp1252"


def sniff_delimiter(first_line: str) -> str:
    best, count = ",", 0
    for d in DELIMS:
        n = len(next(csv.reader([first_line], delimiter=d), []))
        if n > count:
            best, count = d, n
    return best


def open_reader(path: Path, enc: str):
    f = open(path, encoding=enc, errors="replace", newline="")
    first = ""
    for line in f:
        if line.strip():
            first = line
            break
    f.seek(0)
    return f, csv.reader(f, delimiter=sniff_delimiter(first))


def records(reader):
    """Rows of the CSV with fully blank lines dropped."""
    for r in reader:
        if any(c.strip() for c in r):
            yield r


def safe_name(value: str) -> str:
    s = BAD_NAME.sub("_", value).strip(" .")[:80] or "(blank)"
    return f"_{s}" if s.split(".")[0].upper() in RESERVED else s


def even_parts(total: int, k: int):
    """Row index -> part index so k parts differ by at most one row: 10 rows into 4 files -> 3, 3, 2, 2."""
    base, extra = divmod(total, k)
    big = extra * (base + 1)
    return lambda i: i // (base + 1) if i < big else extra + (i - big) // base


def column_index(header: list[str], col: str) -> int:
    c = (col or "").strip()
    if not c:
        fail("Enter the column to split by (its name or number).")
    names = [h.strip().casefold() for h in header]
    if c.casefold() in names:
        return names.index(c.casefold())
    if c.isdigit() and 1 <= int(c) <= len(header):
        return int(c) - 1
    fail(f'There is no column "{c}". Columns are: {", ".join(h for h in header if h)[:300]}')


def split(path: Path, out_dir: Path, mode: str, amount: int = 0, column: str = "", has_header: bool = True) -> dict:
    """Write the parts into out_dir (created; must not exist yet). Returns a summary dict."""
    if not path.is_file():
        fail(f"File not found: {path}")
    enc = detect_encoding(path)
    f, reader = open_reader(path, enc)
    out_enc = "utf-8-sig" if enc in ("utf-8-sig", "utf-16", "utf-32") else ("utf-8" if enc == "utf-8" else "cp1252")
    with f:
        try:
            rows = records(reader)
            header = next(rows, None) if has_header else None
            if has_header and header is None:
                fail(f"{path.name} is empty.")
            delim = reader.dialect.delimiter
            if mode == MODES[2]:
                if not has_header:
                    fail("Splitting by a column needs the first row to be the column names.")
                key_col = column_index(header, column)
            elif mode == MODES[1]:
                with _reopen(path, enc) as g:
                    total = sum(1 for _ in records(csv.reader(g, delimiter=delim))) - (1 if has_header else 0)
                if total <= 0:
                    fail(f"{path.name} has no data rows to split.")
                part_of = even_parts(total, amount)
            else:
                part_of = lambda i: i // amount  # noqa: E731
            out_dir.mkdir(parents=True)
        except csv.Error as e:
            fail(f"{path.name} could not be read as CSV: {e}")
        parts: dict[str, list] = {}   # key -> [path, file, writer, rows]
        order: list[str] = []
        n = 0
        try:
            for r in rows:
                if mode == MODES[2]:
                    value = r[key_col].strip() if key_col < len(r) else ""
                    key = value.casefold()
                    label = value
                else:
                    key = str(part_of(n) + 1)
                    label = None
                part = parts.get(key)
                if part is None:
                    if len(parts) >= MAX_PARTS:
                        fail(f"That would make more than {MAX_PARTS} files. Use bigger parts or another column.")
                    name = (f"{path.stem}_{safe_name(label)}" if mode == MODES[2]
                            else f"{path.stem}_part{int(key):03d}")
                    target = _unique(out_dir / f"{name}.csv")
                    part = parts[key] = [target, None, None, 0]
                    order.append(key)
                if part[1] is None or part[1].closed:
                    # Keep at most MAX_OPEN files open at once (Windows limits open files); reopen to append.
                    still_open = [k for k in parts if parts[k][1] is not None and not parts[k][1].closed]
                    for k in still_open[: max(0, len(still_open) - MAX_OPEN + 1)]:
                        parts[k][1].close()
                    new_file = part[1] is None
                    enc_now = out_enc if new_file or out_enc != "utf-8-sig" else "utf-8"  # no second BOM
                    part[1] = open(part[0], "x" if new_file else "a", encoding=enc_now, errors="replace", newline="")
                    part[2] = csv.writer(part[1], delimiter=delim, lineterminator="\r\n")
                    if new_file and header is not None:
                        part[2].writerow(header)
                part[2].writerow(r)
                part[3] += 1
                n += 1
            _close(parts)
        except (csv.Error, OSError, InputError) as e:
            # Remove the half-written parts: the folder was created by this run.
            _close(parts)
            shutil.rmtree(out_dir, ignore_errors=True)
            if isinstance(e, InputError):
                raise
            fail(f"Splitting stopped ({getattr(e, 'strerror', None) or e}); the unfinished parts were removed.")
    if n == 0:
        shutil.rmtree(out_dir, ignore_errors=True)
        fail(f"{path.name} has no data rows to split.")
    return {"rows": n, "header": header, "delimiter": delim, "encoding": enc,
            "parts": [(parts[k][0], parts[k][3]) for k in order]}


def _reopen(path: Path, enc: str):
    return open(path, encoding=enc, errors="replace", newline="")


def _close(parts: dict) -> None:
    for p in parts.values():
        if p[1] is not None and not p[1].closed:
            p[1].close()


def _unique(p: Path) -> Path:
    i = 2
    cand = p
    while cand.exists():
        cand = p.with_name(f"{p.stem} ({i}){p.suffix}")
        i += 1
    return cand
