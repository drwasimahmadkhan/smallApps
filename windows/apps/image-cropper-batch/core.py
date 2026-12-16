"""Crop many images to one aspect ratio (1:1 for Instagram, 16:9 for YouTube, 4:6 for prints...).

The crop is the largest box of the chosen shape that fits inside the photo; nothing is
stretched. Which part is kept is chosen with the anchor (centre, top/left or bottom/right).
"""
from __future__ import annotations

import re

from smallapps_win.images import open_image
from smallapps_win.spec import fail

RATIOS = {
    "1:1 square (Instagram, profile photos)": (1, 1),
    "4:5 portrait (Instagram portrait)": (4, 5),
    "3:2 landscape (6×4 photo print)": (3, 2),
    "2:3 portrait (4×6 photo print)": (2, 3),
    "4:3 landscape": (4, 3),
    "3:4 portrait": (3, 4),
    "16:9 landscape (YouTube, TV)": (16, 9),
    "9:16 portrait (Stories, Reels, TikTok)": (9, 16),
    "5:7 portrait (5×7 print)": (5, 7),
    "Custom (type below)": None,
}
ANCHORS = ["Centre", "Top or left", "Bottom or right"]
MAX_RATIO = 20


def parse_ratio(text: str) -> tuple[float, float]:
    """'16:9', '16x9', '1.91:1' or '4 by 5' -> (16, 9)."""
    s = (text or "").strip().lower()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?::|x|×|/|by)\s*(\d+(?:\.\d+)?)", s)
    if not m:
        fail('Type the custom ratio as width:height, for example 16:9 or 1.91:1.')
    w, h = float(m.group(1)), float(m.group(2))
    if w <= 0 or h <= 0:
        fail("Both sides of the ratio must be greater than 0.")
    if max(w / h, h / w) > MAX_RATIO:
        fail(f"That ratio is too extreme (at most {MAX_RATIO}:1).")
    return w, h


def crop_box(w: int, h: int, rw: float, rh: float, anchor: str = ANCHORS[0]) -> tuple[int, int, int, int]:
    """Largest (left, top, right, bottom) box with ratio rw:rh inside a w×h image."""
    if w * rh <= h * rw:  # image is taller than the ratio: keep full width, cut height
        cw, ch = w, max(1, min(h, int(w * rh / rw + 0.5)))
    else:  # image is wider: keep full height, cut width
        cw, ch = max(1, min(w, int(h * rw / rh + 0.5))), h
    spare_x, spare_y = w - cw, h - ch
    if anchor == ANCHORS[1]:
        x, y = 0, 0
    elif anchor == ANCHORS[2]:
        x, y = spare_x, spare_y
    else:
        x, y = spare_x // 2, spare_y // 2
    return x, y, x + cw, y + ch


def to_8bit(img):
    """16/32-bit grayscale scaled to 8-bit (a plain convert clips everything above 255 to white)."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img


def crop_image(img, rw: float, rh: float, anchor: str, width: int = 0):
    """Cropped (and, if width is set, downsized) image and a note ('' or why it was not resized)."""
    from PIL import Image

    img = to_8bit(img)
    box = crop_box(img.width, img.height, rw, rh, anchor)
    out = img.crop(box)
    note = ""
    if width:
        if width < out.width:
            out = out.resize((width, max(1, int(width * out.height / out.width + 0.5))), Image.Resampling.LANCZOS)
        elif width > out.width:
            note = f"kept {out.width} px wide (smaller than {width}; not enlarged)"
    return out, note


def crop(path, rw: float, rh: float, anchor: str, width: int = 0):
    img = open_image(path)
    exif = img.getexif()
    exif.pop(0x0112, None)  # the photo is already turned upright
    out, note = crop_image(img, rw, rh, anchor, width)
    return out, note, exif.tobytes() if len(exif) else None
