"""Convert photos to grayscale, pure black and white, or sepia."""
from __future__ import annotations

from smallapps_win.images import open_image

STYLES = ["Grayscale", "Black and white (threshold)", "Sepia"]


def convert(path, style: str, threshold: int = 128):
    from PIL import ImageOps

    img = open_image(path)
    alpha = img.getchannel("A") if "A" in img.getbands() else None
    g = ImageOps.grayscale(img)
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
