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
        start = len(w.pages)
        try:
            w.append(r, outline_item=p.stem if bookmarks else None, import_outline=True)
        except Exception:  # noqa: BLE001 - a damaged outline: add the pages without it
            # append() may have added some or all pages before it failed: take them out again,
            # or this file's pages would appear twice.
            while len(w.pages) > start:
                w.remove_page(len(w.pages) - 1)
            for page in r.pages:
                w.add_page(page)
            if bookmarks:
                w.add_outline_item(title=p.stem, page_number=start)
        if len(w.pages) != start + counts[-1]:
            fail(f"{p.name} could not be added in full. Try saving it again with a PDF viewer first.")
    try:
        save(w, out)
    except OSError as e:
        out.with_name(out.name + ".part").unlink(missing_ok=True)
        fail(f"Could not save {out.name} ({e.strerror or e}). Choose another folder or free some disk space.")
    return counts
