"""Convert photos to grayscale, pure black and white, or sepia."""
from __future__ import annotations

from smallapps_win.images import open_image

STYLES = ["Grayscale", "Black and white (threshold)", "Sepia"]


def to_8bit(img):
    """16/32-bit grayscale scaled to 8-bit (a plain convert clips everything above 255 to white)."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    if img.mode == "P" and "transparency" in img.info:
        return img.convert("RGBA")
    return img


def convert_image(img, style: str, threshold: int = 128, autocontrast: bool = False):
    """Grayscale uses the standard luma weights L = 0.299 R + 0.587 G + 0.114 B (ITU-R BT.601)."""
    from PIL import ImageOps

    img = to_8bit(img)
    alpha = img.getchannel("A") if "A" in img.getbands() else None
    g = ImageOps.grayscale(img)
    if autocontrast:
        g = ImageOps.autocontrast(g, cutoff=1)
    if style == STYLES[1]:
        out = g.point(lambda v: 255 if v >= threshold else 0).convert("L")
    elif style == STYLES[2]:
        out = ImageOps.colorize(g, black=(40, 26, 13), white=(255, 240, 192), mid=(160, 120, 80))
    else:
        out = g
    if alpha is not None:
        out = out.convert("RGBA" if out.mode == "RGB" else "LA")
        out.putalpha(alpha)
    return out


def convert(path, style: str, threshold: int = 128, autocontrast: bool = False):
    """(converted image, EXIF bytes or None). Camera details and the date taken are kept; the
    orientation tag is dropped because the picture has already been turned upright."""
    img = open_image(path)
    exif = img.getexif()
    exif.pop(0x0112, None)
    return convert_image(img, style, threshold, autocontrast), (exif.tobytes() if len(exif) else None)
