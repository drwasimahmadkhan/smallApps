"""Table Extractor from PDF core: find tables in PDFs that contain real text and save them as CSV.

Each page's text is read with pypdf in "layout" mode, which keeps every word at its place on the line as
plain characters. A line is split into cells wherever there is a gap of at least N spaces (2 by default:
a single space is the space between words). Consecutive lines with at least two cells make a table when
there are enough of them; one blank line inside a table is allowed. The columns of a table are the stretches
of the line that some row has text in; a row whose text runs across two columns (a long description) is
tolerated when at most a tenth of the rows do that. Each cell goes to the column it overlaps most.

Limits, said plainly: scanned PDFs have no text, so they need OCR first (not part of this app). A cell whose
text wraps onto a second line becomes a second row. Tables drawn as pictures are not found.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.files import csv_safe_cell, is_write_error, move_no_replace, page_ranges, remove_partial, \
    unique_path, write_error_message
from smallapps_win.spec import fail, number

ONE, EACH = "One CSV with every table (a blank row between tables)", "One CSV per table"
LAYOUTS = [ONE, EACH]
MAX_CELLS = 2_000_000


@dataclass
class Table:
    page: int                        # 1-based page number
    rows: list[list[str]] = field(default_factory=list)

    @property
    def cols(self) -> int:
        return max((len(r) for r in self.rows), default=0)


def split_cells(line: str, gap: int) -> list[tuple[int, int, str]]:
    """(start, end, text) of each run of text in the line, runs separated by `gap` or more spaces."""
    out = []
    for m in re.finditer(r"\S+(?: {1,%d}\S+)*" % max(1, gap - 1), line):
        out.append((m.start(), m.end(), m.group(0)))
    return out


def columns(rows: list[list[tuple[int, int, str]]]) -> list[tuple[int, int]]:
    """Column stretches (start, end) from where the rows have text."""
    width = max(e for r in rows for _, e, _ in r)
    cover = [0] * (width + 1)
    for r in rows:
        for s, e, _ in r:
            for x in range(s, e):
                cover[x] += 1
    allowed = len(rows) // 10          # rows that may run across a column gap
    cols, start = [], None
    for x, c in enumerate(cover):
        if c > allowed and start is None:
            start = x
        elif c <= allowed and start is not None:
            cols.append((start, x))
            start = None
    if start is not None:
        cols.append((start, width))
    return cols


def place(cells: list[tuple[int, int, str]], cols: list[tuple[int, int]]) -> list[str]:
    out = [""] * len(cols)
    for s, e, text in cells:
        best = max(range(len(cols)), key=lambda i: (min(e, cols[i][1]) - max(s, cols[i][0]), -abs(cols[i][0] - s)))
        out[best] = (out[best] + " " + text).strip() if out[best] else text
    return out


def tables_in_text(text: str, page: int, gap: int = 2, min_rows: int = 3) -> list[Table]:
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    found: list[Table] = []
    block: list[list[tuple[int, int, str]]] = []
    blank = 0

    def close() -> None:
        if len(block) >= min_rows:
            cols = columns(block)
            if len(cols) >= 2:
                rows = [place(c, cols) for c in block]
                keep = [i for i in range(len(cols)) if any(r[i] for r in rows)]
                found.append(Table(page, [[r[i] for i in keep] for r in rows]))
        block.clear()

    for ln in lines:
        if not ln.strip():
            blank += 1
            if blank > 1 and block:
                close()
            continue
        cells = split_cells(ln, gap)
        if len(cells) >= 2:
            block.append(cells)
        elif block:
            close()
        blank = 0
    if block:
        close()
    return found


def page_text(page) -> str:
    try:
        return page.extract_text(extraction_mode="layout") or ""
    except Exception:  # noqa: BLE001 - layout mode trips on some fonts; plain mode still gives the words
        try:
            return page.extract_text() or ""
        except Exception:  # noqa: BLE001
            return ""


def extract(path: Path, pages: str = "", password: str = "", gap: int = 2, min_rows: int = 3
            ) -> tuple[list[Table], int, int]:
    """(tables, pages read, pages with no text)."""
    from smallapps_win.pdf import open_pdf

    r = open_pdf(path, password or None)
    total = len(r.pages)
    if not total:
        fail(f"{path.name} has no pages.")
    idx = page_ranges(pages, total)
    tables, empty = [], 0
    for i in idx:
        text = page_text(r.pages[i])
        if not text.strip():
            empty += 1
            continue
        tables += tables_in_text(text, i + 1, gap, min_rows)
    if empty == len(idx):
        fail(f"No text was found on the chosen pages of {path.name}. It looks like a scan (a picture of "
             "pages); tables in scans need OCR, which this app does not do.")
    if sum(len(t.rows) * t.cols for t in tables) > MAX_CELLS:
        fail("The tables are too large to save in one go (over 2 million cells). Choose fewer pages.")
    return tables, len(idx), empty


def csv_bytes(tables: list[Table]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    for n, t in enumerate(tables):
        if n:
            w.writerow([])
        width = t.cols
        for row in t.rows:
            w.writerow([csv_safe_cell(c) for c in row + [""] * (width - len(row))])
    return buf.getvalue().encode("utf-8-sig")   # Excel reads Urdu and other scripts with the BOM


def write_new(dest: Path, data: bytes) -> Path:
    dest = unique_path(dest)
    tmp = unique_path(dest.with_name(dest.name + ".part"))
    try:
        tmp.write_bytes(data)
        move_no_replace(tmp, dest)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {dest.name} appeared while saving. Run again.")
    except BaseException as e:
        remove_partial(tmp)
        if is_write_error(e):
            fail(write_error_message(dest, e))
        raise
    return dest


def options(v: dict) -> tuple[int, int, str]:
    gap = number(v.get("gap"), "Spaces between columns", minimum=2, maximum=10, integer=True)
    min_rows = number(v.get("min_rows"), "Fewest rows in a table", minimum=2, maximum=100, integer=True)
    layout = v.get("layout") or ONE
    if layout not in LAYOUTS:
        fail("Choose one CSV or one CSV per table.")
    return gap, min_rows, layout


def save(tables: list[Table], layout: str, base: Path) -> list[Path]:
    if layout == ONE:
        return [write_new(base, csv_bytes(tables))]
    out = []
    for n, t in enumerate(tables, 1):
        out.append(write_new(base.with_name(f"{base.stem} table {n} (page {t.page}).csv"), csv_bytes([t])))
    return out
