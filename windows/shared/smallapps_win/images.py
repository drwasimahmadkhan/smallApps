"""Image helpers shared by the photo apps (built on Pillow).

Every batch app reads images from picked files and/or a folder, writes results into an
output folder and never overwrites an existing file. One bad image never stops the batch.
"""
from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Callable, Iterable

from .files import WalkStats, is_write_error, move_no_replace, remove_partial, split_paths, unique_path, walk_files, write_error_message
from .spec import InputError, fail

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff")
FORMATS = {"JPG": ".jpg", "PNG": ".png", "WebP": ".webp", "BMP": ".bmp", "TIFF": ".tif"}
PIL_FORMAT = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP", ".bmp": "BMP",
              ".tif": "TIFF", ".tiff": "TIFF", ".gif": "GIF", ".ico": "ICO", ".pdf": "PDF"}
FILETYPES = [("Images", " ".join("*" + e for e in IMAGE_EXT)), ("All files", "*.*")]


def collect(files: str = "", folder: str = "", recursive: bool = False, skip: Iterable = (),
            skip_names: Iterable = (), stats: WalkStats | None = None) -> list[Path]:
    """Images from a ';' list of files and/or a folder, in a stable order without repeats.

    The folder is read with files.walk_files, so links and Windows junctions are never followed (a scan cannot
    leave the folder or loop). With recursive=True, subfolders in `skip` (paths) or named by `skip_names`
    (e.g. the app's output folder name, which also matches "name (2)"...) are left out, so results of earlier
    runs are not picked up again. Pass a WalkStats as `stats` to learn what was left out or unreadable."""
    out: list[Path] = []
    picked = (files or "").strip()
    if picked:
        out += split_paths(files, "images", suffixes=IMAGE_EXT)
    f = (folder or "").strip().strip('"')
    if f:
        d = Path(f)
        if not d.is_dir():
            fail(f"Folder not found: {d}")
        found = walk_files(d, recursive, skip=skip, skip_names=skip_names, stats=stats)
        out += sorted((p for p in found if p.suffix.lower() in IMAGE_EXT), key=lambda p: str(p).lower())
    if not picked and not f:
        fail("Choose some images or a folder of images.")
    seen, uniq = set(), []
    for p in out:
        k = os.path.normcase(str(p.resolve()))
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    if not uniq:
        fail("No images found (JPG, PNG, WebP, BMP, GIF or TIFF).")
    return uniq


def output_dir(value: str, first: Path, name: str) -> Path:
    v = (value or "").strip().strip('"')
    d = Path(v) if v else unique_path(first.parent / name)
    d.mkdir(parents=True, exist_ok=True)
    return d


def open_image(path: Path, upright: bool = True):
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        img = Image.open(path)
        img.load()
    except Image.DecompressionBombError as e:
        # Pillow refuses images over about 179 megapixels, which is how crafted "bomb" files are caught.
        raise ValueError("image is too large to open safely") from e
    except (UnidentifiedImageError, OSError, ValueError) as e:
        raise ValueError(f"not a readable image ({e.__class__.__name__})") from e
    if upright:
        img = ImageOps.exif_transpose(img)
    return img


# ---------- 16-bit and 32-bit pictures ----------

SIXTEEN_BIT = ("I;16", "I;16L", "I;16B", "I;16N")
DEEP_MODES = SIXTEEN_BIT + ("I", "F")
# Colour space an ICC profile describes (header bytes 16-20) for each pixel mode.
_ICC_SPACE = {"RGB": b"RGB ", "RGBA": b"RGB ", "RGBX": b"RGB ", "P": b"RGB ", "PA": b"RGB ",
              "L": b"GRAY", "LA": b"GRAY", "1": b"GRAY", "CMYK": b"CMYK", "LAB": b"Lab ",
              **{m: b"GRAY" for m in DEEP_MODES}}


def _deep_range(img) -> tuple[float, float]:
    """(black, white) values of a 16/32-bit grayscale picture.

    16-bit modes always span 0..65535. Mode "I" (32-bit integers) and "F" (floats) say nothing about their
    range, so it is read from the pixels: 0..1 for floats that fit, else 0..255 (8-bit data, left as it is),
    0..65535 (16-bit data, the usual case) or 0..max; data with negative values is stretched from min to max."""
    if img.mode in SIXTEEN_BIT:
        return 0.0, 65535.0
    lo, hi = img.getextrema()
    if lo < 0:
        return float(lo), float(hi if hi > lo else lo + 1)
    if img.mode == "F" and hi <= 1.0:
        return 0.0, 1.0
    for top in (255, 65535):
        if hi <= top:
            return 0.0, float(top)
    return 0.0, float(hi)


def _rescale(img, top: int):
    """Pixels mapped from _deep_range to 0..top, rounded, in mode "I" (or "F" for float pictures)."""
    lo, hi = _deep_range(img)
    src = img.convert("I") if img.mode in SIXTEEN_BIT else img  # I;16B must go through "I": a direct convert clips
    if (lo, hi) == (0.0, float(top)) and src.mode == "I":
        return src
    scale = top / (hi - lo)
    offset = (0.5 * (hi - lo) - lo * top) / (hi - lo)  # 0.5 - lo * scale without rounding error
    return src.point(lambda v: v * scale + offset)


def to_8bit(img):
    """16/32-bit grayscale (I;16, I;16B, I;16L, I, F) scaled to 8-bit "L". A plain convert("L") or
    convert("RGB") clips everything above 255 to white (or loses floats to black). Other modes are returned as
    they are."""
    if img.mode not in DEEP_MODES:
        return img
    out = _rescale(img, 255).convert("L")  # values are already 0..255 (+0.5 rounds); convert truncates and clips
    out.info = dict(img.info)
    return out


def to_16bit(img):
    """16/32-bit grayscale as plain 16-bit "I;16" (which PNG and TIFF keep), scaled like to_8bit but to
    0..65535. Other modes are returned as they are."""
    if img.mode not in DEEP_MODES or img.mode == "I;16":
        return img
    r = _rescale(img, 65535)
    out = (r.convert("I") if r.mode == "F" else r).convert("I;16")
    out.info = dict(img.info)
    return out


def flatten(img, background=(255, 255, 255)):
    """RGB copy with transparency painted on a background (for JPG/BMP output). 16/32-bit pictures are scaled
    to 8-bit first instead of being clipped to white or black."""
    from PIL import Image

    if img.mode in DEEP_MODES:
        img = to_8bit(img)
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, background)
        bg.paste(rgba, mask=rgba.getchannel("A"))
        return bg
    return img.convert("RGB") if img.mode != "RGB" else img


def _icc_for(fmt: str, mode: str, icc: bytes | None) -> bytes | None:
    """The profile, if it describes the pixels as saved (a CMYK profile on RGB pixels would be wrong)."""
    if not icc or len(icc) < 20:
        return None
    space = b"RGB " if fmt == "WEBP" else _ICC_SPACE.get(mode)  # WebP stores every picture as RGB(A)
    return icc if icc[16:20] == space else None


DPI_FORMATS = ("JPEG", "PNG", "TIFF", "BMP")  # formats Pillow writes a resolution into


def _valid_dpi(dpi) -> tuple[float, float] | None:
    """(x, y) when both are positive finite numbers (a JPEG with only an aspect ratio has none), else None."""
    try:
        x, y = (float(d) for d in dpi)
    except (TypeError, ValueError):
        return None
    return (x, y) if all(math.isfinite(d) and d > 0 for d in (x, y)) else None


def save_image(img, path: Path, quality: int = 90, exif: bytes | None = None, keep_depth: bool | None = None,
               icc_profile: bytes | None = None, dpi=None) -> Path:
    """Save through a temporary .part file, so a failed save leaves nothing behind.

    16/32-bit grayscale is scaled to 8-bit for formats without 16-bit (JPG, WebP, BMP, GIF). For PNG and TIFF:
    keep_depth=None (default) keeps 16-bit pictures (I;16, I;16B...) 16-bit as before and makes "I"/"F" 8-bit;
    True keeps every deep picture as 16-bit; False always makes 8-bit.
    The ICC colour profile (icc_profile, or the image's own) is kept when the format can hold it and it suits
    the saved pixels; pass icc_profile=b"" to drop it.
    The resolution (dpi=None: the image's own img.info["dpi"], which JPG keeps only in its JFIF header) is kept
    for JPG, PNG, TIFF and BMP, so a re-saved scan or photo still prints at the same size; pass dpi=(x, y) to
    set it or dpi=() to leave it out."""
    fmt = PIL_FORMAT[path.suffix.lower()]
    icc = img.info.get("icc_profile") if icc_profile is None else icc_profile
    keep_dpi = _valid_dpi(img.info.get("dpi") if dpi is None else dpi)  # read before flatten() drops img.info
    kw: dict = {}
    if img.mode in DEEP_MODES:
        deep_ok = fmt in ("PNG", "TIFF") and keep_depth is not False and (keep_depth or img.mode in SIXTEEN_BIT)
        img = to_16bit(img) if deep_ok else to_8bit(img)
    if fmt in ("JPEG", "BMP"):
        img = img.convert("L") if img.mode in ("L", "1", "LA") and "A" not in img.getbands() else flatten(img)
    elif fmt in ("PNG", "WEBP", "TIFF") and img.mode not in ("RGB", "RGBA", "L", "LA", "P", "1", "I;16"):
        img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
    if fmt == "JPEG":
        kw.update(quality=quality, optimize=True, progressive=True)
    elif fmt == "WEBP":
        kw.update(quality=quality, method=6)
    elif fmt == "PNG":
        kw.update(optimize=True)
    if exif and fmt in ("JPEG", "WEBP", "PNG", "TIFF"):
        kw["exif"] = exif
    if fmt in ("JPEG", "WEBP", "PNG", "TIFF"):
        kw["icc_profile"] = _icc_for(fmt, img.mode, icc)  # None: PNG/TIFF would otherwise copy a wrong one
    if keep_dpi and fmt in DPI_FORMATS:
        kw["dpi"] = keep_dpi
    # A file already at `path` is one the caller chose to replace (an in-place edit). Otherwise the finished
    # picture never replaces a file that appeared there after the name was chosen (another program, a 2nd run).
    replace = path.exists()
    tmp = unique_path(path.with_name(path.name + ".part"))  # never write over a user's own "x.jpg.part"
    try:
        img.save(tmp, fmt, **kw)
        if replace:
            tmp.replace(path)
        else:
            move_no_replace(tmp, path)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {path.name} appeared in {path.parent} while this one was being made, so it was left "
             "as it is and nothing was saved. Run again to save under a new name.")
    except PermissionError:
        remove_partial(tmp)
        fail(f"Cannot write {path}. Choose another folder.")
    except BaseException as e:
        remove_partial(tmp)
        if is_write_error(e):  # disk full, path too long, folder gone...: plain words, not "Unexpected error"
            fail(write_error_message(path, e))
        raise
    return path


def run_batch(paths: list[Path], out_dir: Path, work: Callable[[Path], tuple], ) -> tuple[list[list], int]:
    """work(path) -> (image, suffix[, quality[, exif]]). Returns table rows and the count of saved files."""
    rows, ok = [], 0
    for p in paths:
        try:
            res = work(p)
            img, suffix = res[0], res[1]
            quality = res[2] if len(res) > 2 else 90
            exif = res[3] if len(res) > 3 else None
            dest = save_image(img, unique_path(out_dir / (p.stem + suffix)), quality, exif)
            rows.append([p.name, dest.name, f"{img.width}×{img.height}", size_text(dest.stat().st_size)])
            ok += 1
        except (ValueError, InputError) as e:  # InputError is not a ValueError: a failed save (fail()) skips one image
            rows.append([p.name, f"Skipped: {e}", "", ""])
    return rows, ok


def size_text(n: float) -> str:
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024
    return ""


def make_test_image(path: Path, size=(120, 80), color=(200, 30, 30), mode="RGB", exif_orientation=None,
                    gps=False, taken: str | None = None) -> Path:
    """Tests only: write a small image, optionally with an EXIF orientation tag, GPS data and a date taken.

    EXIF is written when any of exif_orientation, gps or taken is given; with orientation or GPS but no
    `taken`, the date taken is 2024:05:06 07:08:09 (as before)."""
    from PIL import Image

    img = Image.new(mode, size, color if mode != "RGBA" else color + (128,))
    kw = {}
    if exif_orientation or gps or taken is not None:
        ex = Image.Exif()
        if exif_orientation:
            ex[0x0112] = exif_orientation
        if gps:
            ex[0x8825] = {1: "N", 2: (31.0, 30.0, 0.0), 3: "E", 4: (74.0, 20.0, 0.0)}
        ex[0x0110] = "TestCam"
        ex.get_ifd(0x8769)[0x9003] = taken if taken is not None else "2024:05:06 07:08:09"
        kw["exif"] = ex.tobytes()
    img.save(path, **kw)
    return path
