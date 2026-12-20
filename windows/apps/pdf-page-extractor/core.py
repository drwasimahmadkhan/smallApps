"""Save chosen pages (in the chosen order) as a new PDF, or a copy without them."""
from __future__ import annotations

import re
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
    # "1-3, 7," or "1,,3" (a stray comma or ';') is what people type; it is not an error
    # 1–3 typed or copied from Word or a PDF uses an en dash (or a minus sign); it means the same as 1-3
    pages = re.sub("[\u2010-\u2015\u2212]", "-", pages)
    pages = ",".join(part for part in re.split(r"[,;]", pages) if part.strip())
    if not pages:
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
