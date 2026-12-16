"""Shrink photos: re-encode at a chosen quality and optionally limit the longest side."""
from __future__ import annotations

import io
import shutil
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.images import PIL_FORMAT, flatten, open_image, save_image


def compress(src: Path, out_dir: Path, quality: int, max_side: int, fmt_suffix: str | None,
             strip: bool) -> tuple[Path, int, int, bool]:
    """Returns (saved file, old bytes, new bytes, kept_original)."""
    from PIL import Image

    img = open_image(src)
    had_meta = bool(img.getexif()) or "xmp" in img.info or "XML:com.adobe.xmp" in img.info
    resized = bool(max_side and max(img.size) > max_side)
    if resized:
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    suffix = fmt_suffix or src.suffix.lower()
    if PIL_FORMAT.get(suffix) not in ("JPEG", "WEBP", "PNG"):
        suffix = ".jpg"
    exif = None
    if not strip:
        ex = img.getexif()
        ex[0x0112] = 1
        exif = ex.tobytes()
    if suffix in (".jpg", ".jpeg", ".webp"):
        img = to_8bit(img)
    if suffix == ".png" and quality < 100:
        # PNG has no quality setting; reduce to a 256-colour palette instead (good for screenshots).
        img = img.convert("RGBA").quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
    dest = unique_path(out_dir / (src.stem + suffix))
    save_image(img, dest, quality, exif)
    old, new = src.stat().st_size, dest.stat().st_size
    if new >= old and suffix == src.suffix.lower() and not resized and not (strip and had_meta):
        # Compressing made it bigger: keep the original bytes instead (unless that would bring back
        # the camera details and location the user asked to remove).
        shutil.copyfile(src, dest)
        return dest, old, old, True
    return dest, old, new, False


def to_8bit(img):
    """16/32-bit grayscale scaled to 8-bit for JPG/WebP (a plain convert clips it to white)."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img
