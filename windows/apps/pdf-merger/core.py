"""Merge several PDFs into one, in the order given."""
from __future__ import annotations

import re
from pathlib import Path

from smallapps_win.pdf import open_pdf, save
from smallapps_win.spec import fail


def natural_key(p: Path):
    """'part2' before 'part10', ignoring case."""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", p.name.lower())]


def merge(paths: list[Path], out: Path, bookmarks: bool = True) -> list[int]:
    """Write the merged PDF; returns the page count of each input.

    Each file keeps its own bookmarks and links; with `bookmarks` they are nested under one
    bookmark per file."""
    from pypdf import PdfWriter

    w = PdfWriter()
    counts = []
    for p in paths:
        r = open_pdf(p)
        if not len(r.pages):
            fail(f"{p.name} has no pages.")
        counts.append(len(r.pages))
        try:
            w.append(r, outline_item=p.stem if bookmarks else None, import_outline=True)
        except Exception:  # noqa: BLE001 - a damaged outline: add the pages without it
            start = len(w.pages)
            for page in r.pages:
                w.add_page(page)
            if bookmarks:
                w.add_outline_item(title=p.stem, page_number=start)
    save(w, out)
    return counts
