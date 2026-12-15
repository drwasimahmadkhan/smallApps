"""Convert images between JPG, PNG, WebP, BMP and TIFF."""
from __future__ import annotations

from smallapps_win.images import open_image


def convert(path, keep_metadata: bool):
    img = open_image(path)  # turned upright, so the orientation tag must not be kept as-is
    exif = None
    if keep_metadata:
        ex = img.getexif()
        if ex:
            ex[0x0112] = 1
            exif = ex.tobytes()
    return img, exif
