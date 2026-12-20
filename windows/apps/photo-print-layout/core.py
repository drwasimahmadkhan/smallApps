"""Arrange copies of photos on a printable page (A4, Letter or photo paper) at their real size.

Each photo is cropped (centred) to the print shape, so nothing is stretched, and placed in a
grid centred on the page. The grid is tried with the prints upright and turned sideways, and
the way that fits more copies is used. Print the PDF at 100% / "actual size" (not "fit to page")
so a 35×45 mm photo comes out exactly 35×45 mm.
"""
from __future__ import annotations

import math

from smallapps_win.images import flatten, open_image
from smallapps_win.spec import fail

MM_PER_INCH = 25.4
# (width mm, height mm, is an ID photo) - ID photos stay portrait; prints follow the photo's shape.
SIZES = {
    "Passport 35×45 mm (Pakistan, UK, EU, India)": (35, 45, True),
    "US passport / visa 2×2 in (51×51 mm)": (50.8, 50.8, True),
    "Canada passport 50×70 mm": (50, 70, True),
    "China visa 33×48 mm": (33, 48, True),
    "Wallet 2.5×3.5 in": (63.5, 88.9, False),
    "3.5×5 in (3R)": (88.9, 127, False),
    "4×6 in (4R)": (101.6, 152.4, False),
    "5×7 in (5R)": (127, 177.8, False),
}
PAPERS = {
    "A4 (210×297 mm)": (210, 297),
    "Letter (8.5×11 in)": (215.9, 279.4),
    "4×6 in photo paper": (101.6, 152.4),
    "5×7 in photo paper": (127, 177.8),
    "A5 (148×210 mm)": (148, 210),
}
FORMATS = ["PDF (prints at exact size)", "JPG (one image per page)"]
MAX_PAGES = 50
MAX_PAGE_PIXELS = 60_000_000


def grid(paper_w, paper_h, item_w, item_h, margin, gap) -> tuple[int, int]:
    uw, uh = paper_w - 2 * margin, paper_h - 2 * margin
    if uw < item_w or uh < item_h:
        return 0, 0
    eps = 1e-9
    return int((uw + gap) / (item_w + gap) + eps), int((uh + gap) / (item_h + gap) + eps)


def layout(paper: tuple[float, float], item: tuple[float, float], margin: float, gap: float) -> dict:
    """Best grid: cols, rows, per_page, cell (w, h) in mm, top-left of each cell in mm."""
    best = None
    for w, h in ((item[0], item[1]), (item[1], item[0])):
        cols, rows = grid(paper[0], paper[1], w, h, margin, gap)
        if best is None or cols * rows > best[0] * best[1]:
            best = (cols, rows, w, h)
    cols, rows, w, h = best
    if cols * rows == 0:
        fail("That print size does not fit on that paper with these margins. Choose bigger paper or smaller margins.")
    x0 = (paper[0] - (cols * w + (cols - 1) * gap)) / 2
    y0 = (paper[1] - (rows * h + (rows - 1) * gap)) / 2
    spots = [(x0 + c * (w + gap), y0 + r * (h + gap)) for r in range(rows) for c in range(cols)]
    return {"cols": cols, "rows": rows, "per_page": cols * rows, "cell": (w, h), "spots": spots,
            "turned": (w, h) != (item[0], item[1])}


def px(mm: float, dpi: int) -> int:
    return int(mm * dpi / MM_PER_INCH + 0.5)


def to_8bit(img):
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img


def prepare(img, item_w: float, item_h: float, is_id: bool, cell: tuple[int, int]):
    """Photo cropped to the print's shape (centred) and scaled to fill a cell of cell pixels."""
    from PIL import Image

    img = flatten(to_8bit(img))
    w, h = item_w, item_h
    if not is_id and (img.width > img.height) != (w > h) and w != h:
        w, h = h, w  # a landscape photo becomes a landscape print
    if img.width * h > img.height * w:  # too wide: cut the sides
        cw, ch = max(1, int(img.height * w / h + 0.5)), img.height
    else:
        cw, ch = img.width, max(1, int(img.width * h / w + 0.5))
    x, y = (img.width - cw) // 2, (img.height - ch) // 2
    img = img.crop((x, y, x + cw, y + ch))
    if (w > h) != (cell[0] > cell[1]) and w != h:
        img = img.transpose(Image.Transpose.ROTATE_90)
    small = img.width < cell[0] or img.height < cell[1]
    return img.resize(cell, Image.Resampling.LANCZOS), small


def plan(item: tuple[float, float, bool], paper: tuple[float, float], margin: float, gap: float, dpi: int) -> dict:
    lay = layout(paper, item[:2], margin, gap)
    lay["page_px"] = (px(paper[0], dpi), px(paper[1], dpi))
    lay["cell_px"] = (px(lay["cell"][0], dpi), px(lay["cell"][1], dpi))
    if lay["page_px"][0] * lay["page_px"][1] > MAX_PAGE_PIXELS:
        fail("The page is too large at that DPI. Choose a lower DPI.")
    return lay


def pages(photos: list, lay: dict, copies: int, dpi: int, cut_lines: bool):
    """photos: [(name, image already prepared to the cell size)]. Yields (page image, [names placed])."""
    from PIL import Image, ImageDraw

    per = lay["per_page"]
    queue = []
    for name, img in photos:
        queue += [(name, img)] * (copies or per)
    n_pages = math.ceil(len(queue) / per)
    if n_pages > MAX_PAGES:
        fail(f"That needs {n_pages} pages; {MAX_PAGES} is the most at once. Use fewer copies or photos.")
    cw, ch = lay["cell_px"]
    for k in range(n_pages):
        page = Image.new("RGB", lay["page_px"], (255, 255, 255))
        draw = ImageDraw.Draw(page)
        placed = []
        for (name, img), (xm, ym) in zip(queue[k * per:(k + 1) * per], lay["spots"]):
            x, y = px(xm, dpi), px(ym, dpi)
            page.paste(img, (x, y))
            if cut_lines:
                draw.rectangle((x - 1, y - 1, x + cw, y + ch), outline=(170, 170, 170), width=1)
            placed.append(name)
        yield page, placed


def load(path):
    return open_image(path)
