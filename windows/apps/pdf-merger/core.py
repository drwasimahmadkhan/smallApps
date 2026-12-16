"""Merge several PDFs into one, in the order given."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.pdf import open_pdf, save


def merge(paths: list[Path], out: Path, bookmarks: bool = True) -> int:
    from pypdf import PdfWriter

    w = PdfWriter()
    for p in paths:
        r = open_pdf(p)
        start = len(w.pages)
        for page in r.pages:
            w.add_page(page)
        if bookmarks:
            w.add_outline_item(title=p.stem, page_number=start)
    save(w, out)
    return len(w.pages)
