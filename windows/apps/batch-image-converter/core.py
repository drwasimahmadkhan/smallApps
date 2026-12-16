"""Convert images between JPG, PNG, WebP, BMP and TIFF."""
from __future__ import annotations

import os
import re
import stat as stat_mod
from pathlib import Path

from smallapps_win.images import open_image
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

def is_link(path: str) -> bool:
    """A symlink or a Windows junction (Path.rglob walks into junctions, which can reach files outside the folder
    or loop for ever)."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat_mod.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003


def collect_images(files: str, folder: str, recursive: bool, out_value: str, out_names: re.Pattern) -> tuple[list[Path], int]:
    """Images from picked files and/or a folder, like images.collect, but a recursive walk skips links/junctions,
    the chosen output folder and folders this app made on earlier runs (named by `out_names`).
    Returns (images, folders skipped)."""
    from smallapps_win.images import IMAGE_EXT, collect

    f = (folder or "").strip().strip('"')
    if not recursive or not f:
        return collect(files, folder, recursive), 0
    d = Path(f)
    if not d.is_dir():
        fail(f"Folder not found: {d}")
    picked = collect(files, "", False) if (files or "").strip() else []
    out_key = os.path.normcase(os.path.abspath(out_value.strip().strip('"'))) if (out_value or "").strip() else None
    found: list[Path] = []
    skipped = 0
    for dirpath, dirs, names in os.walk(d):
        keep = []
        for name in dirs:
            full = os.path.join(dirpath, name)
            if is_link(full) or out_names.fullmatch(name) or (out_key and os.path.normcase(os.path.abspath(full)) == out_key):
                skipped += 1
            else:
                keep.append(name)
        dirs[:] = keep
        found += [Path(dirpath) / n for n in names if os.path.splitext(n)[1].lower() in IMAGE_EXT
                  and not is_link(os.path.join(dirpath, n))]
    found.sort(key=lambda p: str(p).lower())
    seen, uniq = set(), []
    for p in picked + found:
        k = os.path.normcase(str(p.resolve()))
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    if not uniq:
        fail("No images found (JPG, PNG, WebP, BMP, GIF or TIFF).")
    return uniq, skipped


# ---------- deep (16/32-bit) pictures ----------

DEEP_INT = ("I;16", "I;16L", "I;16B", "I;16N", "I")


def to_8bit(img):
    """16/32-bit grayscale scaled to 8-bit for JPG/WebP/BMP/GIF (a plain convert clips everything above 255 to
    white). 16-bit data is scaled by 255/65535; 32-bit data holding bigger values by its own maximum."""
    if img.mode in DEEP_INT:
        lo, hi = img.convert("I").getextrema() if img.mode != "I" else img.getextrema()
        top = 65535 if img.mode != "I" else (255 if hi <= 255 else 65535 if hi <= 65535 else hi)
        return img.convert("I").point(lambda v: v * (255 / top)).convert("L")
    if img.mode == "F":
        lo, hi = img.getextrema()
        top = 1.0 if hi <= 1.0 else hi  # floats are usually 0..1
        return img.point(lambda v: v * (255 / top)).convert("L")
    return img


def to_16bit(img):
    """For PNG/TIFF, which keep 16-bit grayscale: big-endian 16-bit (common in scanner TIFFs) and 32-bit data
    are turned into plain 16-bit, which Pillow saves. Before, they were turned to RGB and came out white."""
    if img.mode in ("I;16L", "I;16B", "I;16N"):
        return img.convert("I").convert("I;16")  # a direct convert from I;16B clips at 255
    if img.mode == "I":
        lo, hi = img.getextrema()
        if lo >= 0 and hi <= 65535:
            return img.convert("I;16")
        return img.point(lambda v: v * (65535 / max(hi, 1))).convert("I;16")
    if img.mode == "F":
        return to_8bit(img)
    return img


def fit_depth(img, suffix: str):
    return to_8bit(img) if suffix.lower() in (".jpg", ".jpeg", ".bmp", ".webp", ".gif") else to_16bit(img)
