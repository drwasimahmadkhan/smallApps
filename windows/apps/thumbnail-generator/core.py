"""Make thumbnails for a folder of images."""
from __future__ import annotations

import re

from smallapps_win.images import open_image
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
    img.thumbnail((size, size), Image.Resampling.LANCZOS)
    return img


def check_tag(tag: str) -> str:
    tag = (tag or "").strip()
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', tag):
        fail('The text added to file names cannot contain < > : " / \\ | ? *')
    if len(tag) > 50:
        fail("The text added to file names is too long (50 characters at most).")
    return tag


def skip_own_output(paths, root) -> list:
    """Drop images inside earlier 'thumbnails' folders, so a re-run does not thumbnail the thumbnails."""
    out = []
    for p in paths:
        try:
            parts = p.relative_to(root).parts[:-1]
        except ValueError:
            parts = ()
        if not any(OWN_FOLDER.fullmatch(x) for x in parts):
            out.append(p)
    return out
