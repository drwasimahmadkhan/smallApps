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
    if max_side and max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    suffix = fmt_suffix or src.suffix.lower()
    if PIL_FORMAT.get(suffix) not in ("JPEG", "WEBP", "PNG"):
        suffix = ".jpg"
    exif = None
    if not strip:
        ex = img.getexif()
        ex[0x0112] = 1
        exif = ex.tobytes()
    if suffix == ".png" and quality < 100:
        # PNG has no quality setting; reduce to a 256-colour palette instead (good for screenshots).
        img = img.convert("RGBA").quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
    dest = unique_path(out_dir / (src.stem + suffix))
    save_image(img, dest, quality, exif)
    old, new = src.stat().st_size, dest.stat().st_size
    if new >= old and suffix == src.suffix.lower() and not max_side:
        # Compressing made it bigger: keep the original bytes instead.
        shutil.copyfile(src, dest)
        return dest, old, old, True
    return dest, old, new, False
