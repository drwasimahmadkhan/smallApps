"""Make contact sheets: many photo previews with their names on one page."""
from __future__ import annotations

import math
import re
from pathlib import Path

from smallapps_win.images import flatten, open_image
from smallapps_win.spec import fail


def to_8bit(img):
    """16/32-bit grayscale (scanners, medical and astro PNG/TIFF) scaled to 8-bit.

    A plain convert('RGB') clips every value above 255 to white, so a mid-grey 16-bit image came out white."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img


OUTPUT_NAME = re.compile(r"^contact sheet \d{2,}(?: \(\d+\))?\.(?:jpg|png)$|^contact sheets(?: \(\d+\))?\.pdf$",
                         re.IGNORECASE)
MAX_SHEET_PIXELS = 100_000_000  # about 10,000 x 10,000; bigger sheets exhaust memory and most viewers


def is_own_output(path: Path) -> bool:
    """A sheet made by an earlier run ('contact sheet 01.jpg'), so a second run does not include it."""
    return bool(OUTPUT_NAME.match(path.name))


def layout(n: int, cols: int, cell: int, captions: bool, title: bool) -> tuple[int, int]:
    """Pixel size (width, height) of a sheet holding n previews."""
    gap, cap_h = max(6, cell // 20), (max(12, cell // 12) + 8 if captions else 0)
    rows = math.ceil(n / cols)
    title_h = (cell // 5 + 2 * gap) if title else 0
    return cols * cell + (cols + 1) * gap, title_h + rows * (cell + cap_h) + (rows + 1) * gap


def check_size(per_sheet: int, cols: int, cell: int, captions: bool, title: bool) -> None:
    w, h = layout(per_sheet, cols, cell, captions, title)
    if w * h > MAX_SHEET_PIXELS:
        fail(f"A full sheet would be {w}×{h} pixels, which is too large. Use fewer photos per sheet, "
             "fewer columns or a smaller preview size.")


def font(size: int):
    from PIL import ImageFont

    for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def fit_text(draw, text: str, fnt, width: int) -> str:
    """Shorten in the middle so the end of the name (often the number) stays visible."""
    if draw.textlength(text, font=fnt) <= width:
        return text
    head, tail = text[: len(text) // 2], text[len(text) // 2:]
    while head or tail:
        if len(head) >= len(tail):
            head = head[:-1]
        else:
            tail = tail[1:]
        cand = head + "…" + tail
        if draw.textlength(cand, font=fnt) <= width:
            return cand
    return "…"


def sheets(paths: list[Path], cols: int, cell: int, per_sheet: int, captions: bool, title: str = ""):
    """Yield (image, used paths, skipped names) for each sheet."""
    from PIL import Image, ImageDraw, ImageOps

    gap, cap_h = max(6, cell // 20), (max(12, cell // 12) + 8 if captions else 0)
    fnt = font(max(10, cell // 12))
    head = font(max(16, cell // 7))
    for start in range(0, len(paths), per_sheet):
        group = paths[start:start + per_sheet]
        thumbs, skipped = [], []
        for p in group:
            try:
                img = open_image(p)
            except ValueError:
                skipped.append(p.name)
                continue
            img = ImageOps.contain(flatten(to_8bit(img)), (cell, cell), Image.Resampling.LANCZOS)
            thumbs.append((p, img))
        if not thumbs:
            continue
        title_h = (cell // 5 + 2 * gap) if title else 0
        W, H = layout(len(thumbs), cols, cell, captions, bool(title))
        sheet = Image.new("RGB", (W, H), "white")
        d = ImageDraw.Draw(sheet)
        if title:
            d.text((gap, gap), fit_text(d, title, head, W - 2 * gap), fill=(30, 30, 30), font=head)
        for i, (p, img) in enumerate(thumbs):
            r, c = divmod(i, cols)
            x = gap + c * (cell + gap)
            y = title_h + gap + r * (cell + cap_h + gap)
            sheet.paste(img, (x + (cell - img.width) // 2, y + (cell - img.height) // 2))
            if captions:
                d.text((x, y + cell + 4), fit_text(d, p.name, fnt, cell), fill=(60, 60, 60), font=fnt)
        yield sheet, [p for p, _ in thumbs], skipped
