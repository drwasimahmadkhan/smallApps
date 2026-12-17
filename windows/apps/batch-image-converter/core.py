"""Convert images between JPG, PNG, WebP, BMP and TIFF."""
from __future__ import annotations

import re
from pathlib import Path

from smallapps_win.files import WalkStats
from smallapps_win.images import collect, open_image, to_16bit, to_8bit
from smallapps_win.spec import fail

OUT_NAMES = re.compile(r"converted (JPG|PNG|WebP|BMP|TIFF)( \(\d+\))?", re.I)  # folders earlier runs made


def convert(path, keep_metadata: bool, suffix: str = ".png"):
    img = open_image(path)  # turned upright, so the orientation tag must not be kept as-is
    exif = None
    if keep_metadata:
        ex = img.getexif()
        if ex:
            ex[0x0112] = 1
            exif = ex.tobytes()
    return fit_depth(img, suffix), exif


# ---------- choosing images without walking into junctions or earlier results ----------

def collect_images(files: str, folder: str, recursive: bool, out_value: str, out_names: re.Pattern,
                   stats: WalkStats | None = None) -> list[Path]:
    """Images from picked files and/or a folder (images.collect, which never follows links or junctions).
    A recursive walk also leaves out the chosen output folder and folders this app made on earlier runs
    (named by `out_names`); what was left out is counted in `stats`."""
    out = (out_value or "").strip().strip('"')
    return collect(files, folder, recursive, skip=[out] if out else (), skip_names=[out_names], stats=stats)


# ---------- deep (16/32-bit) pictures ----------

def fit_depth(img, suffix: str):
    """16/32-bit grayscale scaled (never clipped to white) to 8-bit for JPG/WebP/BMP/GIF; PNG and TIFF keep
    16 bits (big-endian scanner TIFFs and 32-bit data become plain 16-bit)."""
    return to_8bit(img) if suffix.lower() in (".jpg", ".jpeg", ".bmp", ".webp", ".gif") else to_16bit(img)
