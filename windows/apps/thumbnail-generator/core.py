"""Make thumbnails for a folder of images."""
from __future__ import annotations

from smallapps_win.images import open_image


def thumbnail(path, size: int, square: bool):
    from PIL import Image, ImageOps

    img = open_image(path)
    if square:
        return ImageOps.fit(img, (size, size), Image.Resampling.LANCZOS)
    img.thumbnail((size, size), Image.Resampling.LANCZOS)
    return img
