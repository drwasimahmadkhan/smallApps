"""Split a PDF into several files: every page, every N pages, or custom ranges."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.files import page_ranges
from smallapps_win.pdf import open_pdf, save
from smallapps_win.spec import fail


def plan(total: int, mode: str, every: int = 1, ranges: str = "") -> list[list[int]]:
    if mode == "Every page":
        return [[i] for i in range(total)]
    if mode == "Every N pages":
        if every < 1:
            fail("N must be at least 1.")
        return [list(range(i, min(i + every, total))) for i in range(0, total, every)]
    groups = [g for g in ranges.split(";") if g.strip()]
    if not groups:
        fail('Enter ranges like "1-3; 4-6; 7-" (each part becomes one file).')
    return [page_ranges(g, total) for g in groups]


def split(src: Path, out_dir: Path, groups: list[list[int]]) -> list[Path]:
    from pypdf import PdfWriter

    r = open_pdf(src)
    out_dir.mkdir(parents=True, exist_ok=True)
    digits = max(2, len(str(len(groups))))
    made = []
    for n, g in enumerate(groups, 1):
        w = PdfWriter()
        for i in g:
            w.add_page(r.pages[i])
        first, last = g[0] + 1, g[-1] + 1
        name = f"{src.stem} part {n:0{digits}d} (p{first}" + (f"-{last})" if last != first else ")") + ".pdf"
        made.append(save(w, out_dir / name))
    return made
