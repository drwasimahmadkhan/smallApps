"""Make thumbnails for a folder of images."""
from __future__ import annotations

import re

from smallapps_win.images import DEEP_MODES, open_image
from smallapps_win.spec import fail

OWN_FOLDER = re.compile(r"thumbnails( \(\d+\))?", re.I)


def thumbnail(path, size: int, square: bool):
    """Longest side at most `size` (never enlarged); square crops from the centre."""
    from PIL import Image, ImageOps

    img = open_image(path)
    if img.mode in ("P", "1"):
        img = img.convert("RGBA" if "transparency" in img.info else "RGB")
    if square:
        side = min(size, img.width, img.height)  # a small picture is cropped, not blown up
        return ImageOps.fit(img, (side, side), Image.Resampling.LANCZOS)
    # Pillow's fast pre-shrink (reduce) refuses 16/32-bit grey pictures ("image has wrong mode"),
    # so those are shrunk in one Lanczos step instead.
    gap = None if img.mode in DEEP_MODES else 2.0
    img.thumbnail((size, size), Image.Resampling.LANCZOS, reducing_gap=gap)
    return img


def check_tag(tag: str) -> str:
    tag = (tag or "").strip()
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', tag):
        fail('The text added to file names cannot contain < > : " / \\ | ? *')
    if len(tag) > 50:
        fail("The text added to file names is too long (50 characters at most).")
    return tag


def shown_name(path, root) -> str:
    """The picture's name as shown in the table: with its subfolder when it came from one."""
    try:
        return str(path.relative_to(root))
    except ValueError:
        return path.name
