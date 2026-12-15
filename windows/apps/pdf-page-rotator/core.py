"""Rotate chosen pages of a PDF."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.files import page_ranges
from smallapps_win.pdf import open_pdf, save


def rotate(src: Path, out: Path, pages: str, angle: int) -> int:
    from pypdf import PdfWriter

    r = open_pdf(src)
    chosen = set(page_ranges(pages, len(r.pages)))
    w = PdfWriter()
    for i, p in enumerate(r.pages):
        w.add_page(p)
        if i in chosen:
            w.pages[-1].rotate(angle)
    save(w, out)
    return len(chosen)
