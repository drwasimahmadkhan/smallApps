"""Add page numbers to a PDF."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.files import page_ranges
from smallapps_win.pdf import check_stamp_text, open_pdf, save, stamp, text_width
from smallapps_win.spec import fail

POSITIONS = ["Bottom centre", "Bottom right", "Bottom left", "Top centre", "Top right", "Top left"]
FORMATS = ["1", "Page 1", "Page 1 of N", "1 / N", "- 1 -"]


def label(fmt: str, n: int, total: int) -> str:
    return {"1": f"{n}", "Page 1": f"Page {n}", "Page 1 of N": f"Page {n} of {total}",
            "1 / N": f"{n} / {total}", "- 1 -": f"- {n} -"}[fmt]


def number_pages(src: Path, out: Path, fmt: str, position: str, start: int = 1, size: float = 11,
                 skip_first: bool = False, pages: str = "all", prefix: str = "") -> int:
    from pypdf import PdfWriter

    if prefix:
        prefix = check_stamp_text(prefix, "Prefix") + " "
    r = open_pdf(src)
    chosen = page_ranges(pages or "all", len(r.pages))
    if skip_first:
        chosen = [i for i in chosen if i != 0]
    if not chosen:
        fail("No pages left to number.")
    w = PdfWriter(clone_from=r)
    total = start + len(chosen) - 1
    for k, i in enumerate(sorted(chosen)):
        text = prefix + label(fmt, start + k, total)

        def build(pw: float, ph: float, text=text):
            tw = text_width(text, size)
            margin = 28
            x = {"centre": (pw - tw) / 2, "right": pw - margin - tw, "left": margin}[position.split()[1]]
            y = margin if position.startswith("Bottom") else ph - margin - size * 0.7
            return [{"text": text, "x": x, "y": y, "size": size, "opacity": 1, "gray": 0}]

        stamp(w.pages[i], build)
    save(w, out)
    return len(chosen)
