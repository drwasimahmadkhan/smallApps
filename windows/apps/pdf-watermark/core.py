"""Stamp a text watermark on every page (or chosen pages) of a PDF."""
from __future__ import annotations

import math
from pathlib import Path

from smallapps_win.files import page_ranges
from smallapps_win.pdf import check_stamp_text, open_pdf, save, stamp, text_width
from smallapps_win.spec import fail

POSITIONS = ["Diagonal across the page", "Centre", "Top", "Bottom"]


def items(text: str, position: str, size: float, opacity: float):
    def build(w: float, h: float):
        tw = text_width(text, size)
        if position == "Diagonal across the page":
            angle = math.degrees(math.atan2(h, w))
            s = size
            if tw > 0.9 * math.hypot(w, h):  # shrink long text to fit the diagonal
                s = size * 0.9 * math.hypot(w, h) / tw
                tw = text_width(text, s)
            a = math.radians(angle)
            # start so the text's middle sits at the page centre
            x = w / 2 - math.cos(a) * tw / 2 + math.sin(a) * s * 0.35
            y = h / 2 - math.sin(a) * tw / 2 - math.cos(a) * s * 0.35
            return [{"text": text, "x": x, "y": y, "size": s, "angle": angle, "opacity": opacity, "gray": 0.5}]
        s = min(size, 0.9 * w * size / tw) if tw else size
        tw = text_width(text, s)
        s = min(s, h * 0.8)   # a small page (a label or ticket) gets smaller text so it stays inside
        tw = text_width(text, s)
        margin = min(36.0, h * 0.05)
        y = {"Centre": h / 2 - s * 0.35, "Top": h - margin - s * 0.7, "Bottom": margin}[position]
        y = min(max(y, 0.0), h - s * 0.7)
        return [{"text": text, "x": (w - tw) / 2, "y": y, "size": s, "angle": 0, "opacity": opacity, "gray": 0.5}]

    return build


def watermark(src: Path, out: Path, text: str, position: str, size: float, opacity: float,
              pages: str = "all") -> int:
    from pypdf import PdfWriter

    if position not in POSITIONS:
        fail("Choose where to put the watermark.")
    text = check_stamp_text(text, "Watermark text")
    if len(text) > 200:
        fail("The watermark text is too long (200 characters at most).")
    r = open_pdf(src)
    chosen = set(page_ranges(pages or "all", len(r.pages)))
    w = PdfWriter(clone_from=r)
    for i, page in enumerate(w.pages):
        if i in chosen:
            stamp(page, items(text, position, size, opacity))
    save(w, out)
    return len(chosen)
