"""Combine images into one PDF, one image per page."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.images import flatten, open_image
from smallapps_win.spec import fail

PAGES = {"Same as each image": None, "A4": (210, 297), "Letter": (215.9, 279.4), "Legal": (215.9, 355.6)}
DPI = 150


def page_for(img, page: str, margin_mm: float, orientation: str):
    """The picture placed on a white page of the chosen size (or the picture itself)."""
    from PIL import Image

    img = flatten(img)
    if PAGES[page] is None:
        return img
    w_mm, h_mm = PAGES[page]
    landscape = orientation == "Landscape" or (orientation == "Auto" and img.width > img.height)
    if landscape:
        w_mm, h_mm = h_mm, w_mm
    px = lambda mm: round(mm / 25.4 * DPI)  # noqa: E731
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


def build(paths: list[Path], dest: Path, page: str, margin_mm: float, orientation: str) -> tuple[int, list[str]]:
    pages, skipped = [], []
    for p in paths:
        try:
            pages.append(page_for(open_image(p), page, margin_mm, orientation))
        except ValueError as e:
            skipped.append(f"{p.name}: {e}")
    if not pages:
        fail("None of the images could be read.")
    tmp = dest.with_name(dest.name + ".part")
    pages[0].save(tmp, "PDF", save_all=True, append_images=pages[1:], resolution=DPI)
    tmp.replace(dest)
    return len(pages), skipped
