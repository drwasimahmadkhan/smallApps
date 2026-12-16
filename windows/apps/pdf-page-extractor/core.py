"""Save chosen pages (in the chosen order) as a new PDF, or a copy without them."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.files import page_ranges
from smallapps_win.pdf import open_pdf, save
from smallapps_win.spec import fail

MODES = ["Keep these pages (in this order)", "Remove these pages"]


def extract(src: Path, out: Path, pages: str, mode: str = MODES[0]) -> tuple[list[int], int]:
    """Returns (zero-based pages written, pages in the original)."""
    from pypdf import PdfWriter

    if mode not in MODES:
        fail("Choose whether to keep or remove the pages.")
    if not (pages or "").strip():
        fail("Enter the pages, e.g. 1-3, 7.")
    r = open_pdf(src)
    total = len(r.pages)
    picked = page_ranges(pages, total)
    if mode == MODES[1]:
        drop = set(picked)
        idx = [i for i in range(total) if i not in drop]
        if not idx:
            fail("That would remove every page. Leave at least one page.")
    else:
        idx = picked
    w = PdfWriter()
    for i in idx:
        w.add_page(r.pages[i])
    save(w, out)
    return idx, total
