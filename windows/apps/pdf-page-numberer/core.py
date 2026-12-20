"""Add page numbers to a PDF."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.files import page_ranges
from smallapps_win.pdf import check_stamp_text, open_pdf, save, stamp, text_width
from smallapps_win.spec import fail

POSITIONS = ["Bottom centre", "Bottom right", "Bottom left", "Top centre", "Top right", "Top left",
             "Bottom outside (books: right on odd, left on even)"]
FORMATS = ["1", "Page 1", "Page 1 of N", "1 / N", "- 1 -", "i, ii, iii (roman)"]


def roman(n: int) -> str:
    """1 -> 'i', 4 -> 'iv', 1994 -> 'mcmxciv' (standard subtractive form)."""
    if not 1 <= n <= 3999:
        fail("Roman numerals work for page numbers 1 to 3999.")
    out = ""
    for value, sym in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"),
                       (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= value:
            out += sym
            n -= value
    return out


def label(fmt: str, n: int, total: int) -> str:
    if fmt == FORMATS[5]:
        return roman(n)
    labels = {"1": f"{n}", "Page 1": f"Page {n}", "Page 1 of N": f"Page {n} of {total}",
              "1 / N": f"{n} / {total}", "- 1 -": f"- {n} -"}
    if fmt not in labels:
        fail("Choose a number format.")
    return labels[fmt]


def side(position: str, number: int) -> str:
    """'left', 'centre' or 'right' for this page; 'outside' puts odd numbers right, even left."""
    if position == POSITIONS[6]:
        return "right" if number % 2 else "left"
    return position.split()[1]


def number_pages(src: Path, out: Path, fmt: str, position: str, start: int = 1, size: float = 11,
                 skip_first: bool = False, pages: str = "all", prefix: str = "") -> int:
    from pypdf import PdfWriter

    if position not in POSITIONS:
        fail("Choose where to put the numbers.")
    if fmt not in FORMATS:
        fail("Choose a number format.")
    if prefix:
        prefix = check_stamp_text(prefix, "Prefix") + " "
    r = open_pdf(src)
    chosen = sorted(set(page_ranges(pages or "all", len(r.pages))))  # "1-3, 2" numbers page 2 once
    if skip_first:
        chosen = [i for i in chosen if i != 0]
    if not chosen:
        fail("No pages left to number.")
    w = PdfWriter(clone_from=r)
    total = start + len(chosen) - 1
    for k, i in enumerate(chosen):
        text = prefix + label(fmt, start + k, total)
        pw = float(w.pages[i].cropbox.width if w.pages[i].rotation % 180 == 0 else w.pages[i].cropbox.height)
        if text_width(text, size) > pw - 2 * 28:
            fail(f'"{text}" is too wide for page {i + 1}. Use a shorter prefix or a smaller text size.')
        where = side(position, i + 1)  # odd/even follows the real page, as in a printed book

        def build(pw: float, ph: float, text=text, where=where):
            tw = text_width(text, size)
            margin = 28
            x = {"centre": (pw - tw) / 2, "right": pw - margin - tw, "left": margin}[where]
            y = margin if position.startswith("Bottom") else ph - margin - size * 0.7
            return [{"text": text, "x": x, "y": y, "size": size, "opacity": 1, "gray": 0}]

        stamp(w.pages[i], build)
    save(w, out)
    return len(chosen), prefix + label(fmt, start, total), prefix + label(fmt, total, total)
