"""Add a plain border to photos."""
from __future__ import annotations

import re

from smallapps_win.images import open_image
from smallapps_win.spec import fail


def parse_color(text: str) -> tuple[int, int, int]:
    t = text.strip().lstrip("#")
    names = {"white": "ffffff", "black": "000000", "grey": "808080", "gray": "808080"}
    t = names.get(t.lower(), t)
    if len(t) == 3:
        t = "".join(c * 2 for c in t)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", t):
        fail('Colour must be a hex code like #ffffff or a name: white, black, grey.')
    return tuple(int(t[i:i + 2], 16) for i in (0, 2, 4))


def border_px(img, value: float, unit: str) -> int:
    return max(1, round(min(img.size) * value / 100)) if unit == "% of shorter side" else int(value)


def add_border(path, value: float, unit: str, color: tuple[int, int, int]):
    from PIL import ImageOps

    img = open_image(path)
    b = border_px(img, value, unit)
    fill = color + (255,) if img.mode == "RGBA" else color
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
    return ImageOps.expand(img, border=b, fill=fill)
