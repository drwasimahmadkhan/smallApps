"""Add a plain border to photos."""
from __future__ import annotations

import re

from smallapps_win.images import open_image
from smallapps_win.spec import fail


def to_8bit(img):
    """16/32-bit grayscale (scanners, medical and astro PNG/TIFF) scaled to 8-bit.

    A plain convert('RGB') clips every value above 255 to white, so a mid-grey 16-bit image came out white."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img

UNITS = ["% of shorter side", "pixels"]
SHAPES = ["Even border all round", "Pad to a square (for Instagram)"]
NAMES = {"white": "ffffff", "black": "000000", "grey": "808080", "gray": "808080", "silver": "c0c0c0",
         "red": "ff0000", "green": "008000", "blue": "0000ff", "navy": "000080", "yellow": "ffff00",
         "cream": "fffdd0", "beige": "f5f5dc", "brown": "8b4513", "pink": "ffc0cb", "gold": "ffd700"}


def parse_color(text: str) -> tuple[int, int, int]:
    t = (text or "").strip().lstrip("#")
    t = NAMES.get(t.lower(), t)
    if len(t) == 3:
        t = "".join(c * 2 for c in t)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", t):
        fail("Colour must be a hex code like #ffffff or a name such as white, black, grey, cream or navy.")
    return tuple(int(t[i:i + 2], 16) for i in (0, 2, 4))


def border_px(img, value: float, unit: str) -> int:
    if unit == UNITS[0]:
        return max(1, round(min(img.size) * value / 100))
    return max(1, round(value))


def padding(w: int, h: int, b: int, shape: str) -> tuple[int, int, int, int]:
    """(left, top, right, bottom) border widths; 'square' pads the shorter side so the result is square."""
    left = right = top = bottom = b
    if shape == SHAPES[1]:
        W, H = w + 2 * b, h + 2 * b
        side = max(W, H)
        extra_w, extra_h = side - W, side - H
        left += extra_w // 2
        right += extra_w - extra_w // 2
        top += extra_h // 2
        bottom += extra_h - extra_h // 2
    return left, top, right, bottom


def add_border(path, value: float, unit: str, color: tuple[int, int, int], shape: str = SHAPES[0]):
    return add_border_image(open_image(path), value, unit, color, shape)


def border_job(path, value: float, unit: str, color: tuple[int, int, int], shape: str = SHAPES[0]):
    """(bordered image, suffix, JPEG quality, EXIF) for run_batch. The camera details and date taken are kept;
    the orientation tag is reset because the picture has already been turned upright."""
    img = open_image(path)
    exif = None
    ex = img.getexif()
    if ex:
        ex[0x0112] = 1
        exif = ex.tobytes()
    return add_border_image(img, value, unit, color, shape), path.suffix.lower(), 92, exif


def add_border_image(img, value: float, unit: str, color: tuple[int, int, int], shape: str = SHAPES[0]):
    from PIL import Image

    img = to_8bit(img)
    if img.mode not in ("RGB", "RGBA"):
        transparent = "A" in img.getbands() or (img.mode == "P" and "transparency" in img.info)
        img = img.convert("RGBA" if transparent else "RGB")
    b = border_px(img, value, unit)
    left, top, right, bottom = padding(img.width, img.height, b, shape)
    W, H = img.width + left + right, img.height + top + bottom
    if W * H > 150_000_000:
        raise ValueError(f"the result ({W}×{H}) would be too large")
    canvas = Image.new(img.mode, (W, H), color + (255,) if img.mode == "RGBA" else color)
    canvas.paste(img, (left, top))
    return canvas
