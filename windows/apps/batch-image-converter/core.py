"""Convert images between JPG, PNG, WebP, BMP and TIFF."""
from __future__ import annotations

from smallapps_win.images import open_image

# Formats that hold 8 bits per channel only.
EIGHT_BIT = {".jpg", ".jpeg", ".bmp", ".webp", ".gif"}


def to_8bit(img):
    """16-bit and 32-bit grayscale scaled down to 8-bit (a plain convert would clip everything above 255 to white)."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        hi = img.getextrema()[1] if img.mode == "I" else 65535
        scale = 255 / (65535 if img.mode != "I" or hi > 255 else 255)
        return img.convert("I").point(lambda v: v * scale).convert("L")
    if img.mode == "F":
        return img.point(lambda v: v * 255).convert("L")
    return img


def convert(path, keep_metadata: bool, suffix: str = ".png"):
    img = open_image(path)  # turned upright, so the orientation tag must not be kept as-is
    exif = None
    if keep_metadata:
        ex = img.getexif()
        if ex:
            ex[0x0112] = 1
            exif = ex.tobytes()
    if suffix.lower() in EIGHT_BIT:
        img = to_8bit(img)
    return img, exif
