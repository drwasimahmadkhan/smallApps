"""Save chosen pages (in the chosen order) as a new PDF."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.files import page_ranges
from smallapps_win.pdf import open_pdf, save


def extract(src: Path, out: Path, pages: str) -> list[int]:
    from pypdf import PdfWriter

    r = open_pdf(src)
    idx = page_ranges(pages, len(r.pages))
    w = PdfWriter()
    for i in idx:
        w.add_page(r.pages[i])
    save(w, out)
    return idx
