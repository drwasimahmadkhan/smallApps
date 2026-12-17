"""Rotate chosen pages of a PDF."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.files import page_ranges
from smallapps_win.pdf import open_pdf, save
from smallapps_win.spec import fail

# 0 means "set back to upright" rather than "turn by 0".
ANGLES = {"90° clockwise": 90, "180°": 180, "90° anti-clockwise": 270, "Back to normal (undo rotation)": 0}


def choose(pages: str, total: int) -> list[int]:
    """Zero-based page indexes from '1-3, 5', 'all', 'odd' or 'even'."""
    s = (pages or "").strip().lower()
    if s in ("odd", "odd pages"):
        return list(range(0, total, 2))
    if s in ("even", "even pages"):
        if total < 2:
            fail("This PDF has no even pages.")
        return list(range(1, total, 2))
    return sorted(set(page_ranges(s, total)))


def rotate(src: Path, out: Path, pages: str, angle: int) -> tuple[int, int, list[int]]:
    """Returns (pages rotated, total pages, chosen indexes)."""
    from pypdf import PdfWriter
    from pypdf.generic import NameObject, NumberObject

    if angle not in ANGLES.values():
        fail("Choose how far to rotate.")
    r = open_pdf(src)
    chosen = choose(pages, len(r.pages))
    w = PdfWriter(clone_from=r)  # keeps bookmarks, links and form fields
    for i in chosen:
        page = w.pages[i]
        # Adds to any rotation the page already has, kept as 0, 90, 180 or 270 (some PDFs store 450 or -90).
        page[NameObject("/Rotate")] = NumberObject(0 if angle == 0 else (current(page) + angle) % 360)
    save(w, out)
    return len(chosen), len(r.pages), chosen


def current(page) -> int:
    """The page's existing turn as 0, 90, 180 or 270. A damaged value (45, 'x') counts as the nearest quarter turn
    or upright, so one odd page cannot stop the whole file."""
    try:
        value = page.get("/Rotate", 0)
        value = float((value.get_object() if hasattr(value, "get_object") else value) or 0)
    except (TypeError, ValueError):
        return 0
    if value != value or abs(value) > 1e6:  # NaN or absurd
        return 0
    return int(round(value / 90)) * 90 % 360


def describe(idx: list[int]) -> str:
    """[0,1,2,4] -> '1-3, 5'."""
    parts, i = [], 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and idx[j + 1] == idx[j] + 1:
            j += 1
        parts.append(str(idx[i] + 1) if i == j else f"{idx[i] + 1}-{idx[j] + 1}")
        i = j + 1
    return ", ".join(parts)
