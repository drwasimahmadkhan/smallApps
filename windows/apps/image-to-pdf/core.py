"""Combine images into one PDF, one image per page."""
from __future__ import annotations

import io
import re
from pathlib import Path

from smallapps_win.images import flatten, open_image
from smallapps_win.pdf import save
from smallapps_win.spec import fail

ORIENTATIONS = ["Auto", "Portrait", "Landscape"]
PAGES = {"Same as each image": None, "A4": (210, 297), "Letter": (215.9, 279.4), "Legal": (215.9, 355.6)}
DPI = 150
QUALITY = {"Standard (150 dpi, smaller file)": 150, "Print (300 dpi)": 300}


def natural_key(p: Path):
    """'page2' before 'page10' (numbers compared by value), ignoring case."""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", p.name.lower())]


def page_for(img, page: str, margin_mm: float, orientation: str, dpi: int = DPI):
    """The picture placed on a white page of the chosen size (or the picture itself)."""
    from PIL import Image

    if page not in PAGES:
        fail("Choose a page size.")
    if orientation not in ORIENTATIONS:
        fail("Choose the orientation: Auto, Portrait or Landscape.")
    if PAGES[page] is None:
        return flatten(img)
    img = flatten(img)
    w_mm, h_mm = PAGES[page]
    landscape = orientation == "Landscape" or (orientation == "Auto" and img.width > img.height)
    if landscape:
        w_mm, h_mm = h_mm, w_mm
    px = lambda mm: round(mm / 25.4 * dpi)  # noqa: E731
    W, H, m = px(w_mm), px(h_mm), px(margin_mm)
    if 2 * m >= min(W, H):
        fail("The margin is too large for this page size.")
    box_w, box_h = W - 2 * m, H - 2 * m
    s = min(box_w / img.width, box_h / img.height, 1.0)  # shrink to fit, never blow up small images
    nw, nh = max(1, round(img.width * s)), max(1, round(img.height * s))
    pic = img.resize((nw, nh), Image.Resampling.LANCZOS) if (nw, nh) != img.size else img
    canvas = Image.new("RGB", (W, H), "white")
    canvas.paste(pic, ((W - nw) // 2, (H - nh) // 2))
    return canvas


def own_dpi(img, fallback: int) -> float:
    """The resolution saved in the picture (a 300 dpi scan of an A4 page stays A4), else `fallback`.
    Values outside 50 to 2400 (0 or 1, written by some programs) are not trusted."""
    try:
        d = float(img.info.get("dpi", (0, 0))[0])
    except (TypeError, ValueError, IndexError):
        return fallback
    return d if 50 <= d <= 2400 else fallback


def build(paths: list[Path], dest: Path, page: str, margin_mm: float, orientation: str,
          dpi: int = DPI) -> tuple[int, list[str]]:
    """Write the PDF one page at a time (only compressed pages are kept in memory)."""
    from pypdf import PdfReader, PdfWriter

    writer, skipped, n = PdfWriter(), [], 0
    for p in paths:
        try:
            img = open_image(p)
            res = own_dpi(img, dpi) if PAGES.get(page, 0) is None else dpi
            pg = page_for(img, page, margin_mm, orientation, dpi)
        except ValueError as e:
            skipped.append(f"{p.name}: {e}")
            continue
        buf = io.BytesIO()
        pg.save(buf, "PDF", resolution=res)
        writer.add_page(PdfReader(buf).pages[0])
        n += 1
    if not n:
        fail("None of the images could be read.")
    save(writer, dest)  # through a .part file; disk full, no permission, long path -> plain words
    return n, skipped
