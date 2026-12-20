"""Photo Collage Builder core: photos placed in an even grid on one canvas, with equal gaps.

Cells are worked out so the gaps and the outer margin are exactly the chosen width and the cells
share the remaining pixels (they differ by at most 1 px). Each photo either fills its cell (the
edges are cropped, keeping the centre) or is shown whole on the background colour.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from smallapps_win.files import unique_path  # noqa: F401 - used by app.py
from smallapps_win.images import open_image
from smallapps_win.spec import fail, number

SIZES = {
    "Square 1080 × 1080 (Instagram, WhatsApp)": (1080, 1080),
    "Portrait 1080 × 1350 (Instagram)": (1080, 1350),
    "Landscape 1920 × 1080 (HD screen)": (1920, 1080),
    "4 × 6 inch print, 1800 × 1200 (300 dpi)": (1800, 1200),
    "A4 print, 2480 × 3508 (300 dpi)": (2480, 3508),
    "Custom (size below)": None,
}
FITS = ["Fill each cell (crop the edges)", "Show the whole photo"]
MAX_SIDE = 12000
MAX_PIXELS = 100_000_000
MAX_AUTO = 36
MIN_CELL = 16


OUTPUT_NAME = re.compile(r"^collage(?: \(\d+\))?(?: \d+)?(?: \(\d+\))?\.(?:jpg|jpeg|png)$", re.IGNORECASE)


def is_own_output(path: Path) -> bool:
    """A collage saved by an earlier run into the photo folder ('collage.jpg', 'collage 2.jpg'), so it is not reused."""
    return bool(OUTPUT_NAME.match(path.name))


def parse_color(text: str) -> tuple[int, int, int]:
    from PIL import ImageColor

    t = (text or "").strip()
    if not t:
        fail("Enter a background colour, for example white, black or #F5F5F5.")
    try:
        return ImageColor.getrgb(t)[:3]
    except ValueError:
        fail(f'"{t}" is not a colour. Use a name like white or a code like #F5F5F5.')


def parse_size(text: str) -> tuple[int, int]:
    m = re.fullmatch(r"\s*(\S+)\s*[x×*,]\s*(\S+)\s*", (text or "").lower())
    if not m:
        fail("Enter the custom size as width x height in pixels, e.g. 2000 x 1500.")
    w = number(m.group(1), "Custom width", integer=True, minimum=100, maximum=MAX_SIDE)
    h = number(m.group(2), "Custom height", integer=True, minimum=100, maximum=MAX_SIDE)
    if w * h > MAX_PIXELS:
        fail(f"{w} × {h} is more than {MAX_PIXELS // 1_000_000} megapixels. Choose a smaller size.")
    return w, h


def parse_grid(text: str, n: int) -> tuple[int, int]:
    """'3x2' = 3 columns, 2 rows. 'Auto' picks a near-square grid that holds every photo."""
    t = (text or "").strip().lower()
    if t in ("", "auto"):
        if n > MAX_AUTO:
            fail(f"{n} photos are too many for one automatic grid (up to {MAX_AUTO}). "
                 "Enter a grid like 3x3 to make several collages.")
        cols = math.ceil(math.sqrt(n))
        return cols, math.ceil(n / cols)
    m = re.fullmatch(r"(\S+)\s*[x×*,]\s*(\S+)", t)
    if not m:
        fail("Enter the grid as columns x rows, e.g. 3x3, or Auto.")
    cols = number(m.group(1), "Grid columns", integer=True, minimum=1, maximum=20)
    rows = number(m.group(2), "Grid rows", integer=True, minimum=1, maximum=20)
    return cols, rows


def spans(length: int, count: int, gap: int) -> list[tuple[int, int]]:
    """(start, end) pixel of each cell along one side: gap, cell, gap, cell, ..., gap."""
    avail = length - (count + 1) * gap
    if avail < count * MIN_CELL:
        fail(f"With {count} photos across and {gap} px gaps, the cells would be under {MIN_CELL} px. "
             "Use a smaller gap, fewer photos per row or a bigger canvas.")
    return [(gap * (i + 1) + avail * i // count, gap * (i + 1) + avail * (i + 1) // count) for i in range(count)]


def to_8bit(img):
    """16/32-bit greyscale (scanners, some PNG/TIFF) scaled to 8-bit; a plain convert('RGB') turns it white."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img


def place(canvas, img, box: tuple[int, int, int, int], fill: bool) -> None:
    from PIL import Image, ImageOps

    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    img = to_8bit(img)
    if img.mode in ("RGBA", "LA", "P", "PA"):
        img = img.convert("RGBA")
    else:
        img = img.convert("RGB")
    if fill:
        pic = ImageOps.fit(img, (w, h), Image.Resampling.LANCZOS)
        canvas.paste(pic, (x0, y0), pic if pic.mode == "RGBA" else None)
    else:
        pic = ImageOps.contain(img, (w, h), Image.Resampling.LANCZOS)
        pos = (x0 + (w - pic.width) // 2, y0 + (h - pic.height) // 2)
        canvas.paste(pic, pos, pic if pic.mode == "RGBA" else None)


def collages(paths: list[Path], size: tuple[int, int], cols: int, rows: int, gap: int, background, fill: bool):
    """Yield (canvas, used names, skipped names) for each collage; photos fill the grid row by row."""
    from PIL import Image

    W, H = size
    xs, ys = spans(W, cols, gap), spans(H, rows, gap)
    cells = [(x0, y0, x1, y1) for (y0, y1) in ys for (x0, x1) in xs]
    queue = list(paths)
    while queue:
        canvas = Image.new("RGB", (W, H), background)
        used, skipped = [], []
        while queue and len(used) < len(cells):
            p = queue.pop(0)
            try:
                img = open_image(p)
            except ValueError as e:
                skipped.append(f"{p.name} ({e})")
                continue
            place(canvas, img, cells[len(used)], fill)
            used.append(p.name)
        if used:
            yield canvas, used, skipped
        elif skipped:
            yield None, used, skipped
