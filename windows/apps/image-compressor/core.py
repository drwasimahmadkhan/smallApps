"""Shrink photos: re-encode at a chosen quality and optionally limit the longest side.

- The colour profile (ICC) is kept when it fits the output, so phone photos in Display P3 do not look
  washed out; it is colour information, not personal data, so it is kept even when camera details
  and location are removed.
- 16-bit and 32-bit greyscale images (scans, medical and astronomy files) are scaled to 8 bits
  instead of being clipped to white.
- Subfolders are walked without following links or Windows junctions, the output folders of earlier
  runs are skipped, and the subfolder layout is kept in the output folder.
"""
from __future__ import annotations

import os
import re
import shutil
import stat
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.images import IMAGE_EXT, PIL_FORMAT, collect, flatten, open_image
from smallapps_win.spec import fail

OUT_NAME = "compressed"
_EARLIER_OUTPUT = re.compile(r"compressed( \(\d+\))?", re.IGNORECASE)
_ICC_SPACE = {"RGB": b"RGB ", "RGBA": b"RGB ", "P": b"RGB ", "L": b"GRAY", "LA": b"GRAY"}


def is_link(path) -> bool:
    """A symlink or a Windows junction: never followed, so a walk cannot leave the folder or loop."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT


def _same(a: Path, b: Path | None) -> bool:
    if b is None:
        return False
    try:
        return os.path.normcase(str(a.resolve())) == os.path.normcase(str(b.resolve()))
    except OSError:
        return False


def gather(files: str, folder: str, recursive: bool, out: Path | None = None) -> list[tuple[Path, Path]]:
    """[(image, subfolder to keep in the output)] from picked files and/or a folder."""
    f = (folder or "").strip().strip('"')
    if not (recursive and f):
        return [(p, Path()) for p in collect(files, folder, False)]
    out_list = [(p, Path()) for p in collect(files, "", False)] if (files or "").strip() else []
    root = Path(f)
    if not root.is_dir():
        fail(f"Folder not found: {root}")
    for dirpath, dirs, names in os.walk(root):
        here = Path(dirpath)
        dirs[:] = sorted((d for d in dirs if not is_link(here / d) and not _same(here / d, out)
                          and not (here == root and _EARLIER_OUTPUT.fullmatch(d))), key=str.lower)
        for name in sorted(names, key=str.lower):
            p = here / name
            if p.suffix.lower() in IMAGE_EXT and not p.is_symlink() and p.is_file():
                out_list.append((p, here.relative_to(root)))
    seen, uniq = set(), []
    for p, rel in out_list:
        k = os.path.normcase(str(p.resolve()))
        if k not in seen:
            seen.add(k)
            uniq.append((p, rel))
    if not uniq:
        fail("No images found (JPG, PNG, WebP, BMP, GIF or TIFF).")
    return uniq


def to_8bit(img):
    """16/32-bit grayscale scaled to 8-bit (a plain convert clips it to white)."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img


def _icc_for(img, icc: bytes | None) -> bytes | None:
    """The profile, if it describes the output's colours (a CMYK profile on RGB pixels would be wrong)."""
    if not icc or len(icc) < 20:
        return None
    return icc if icc[16:20] == _ICC_SPACE.get(img.mode) else None


def save(img, path: Path, quality: int, exif: bytes | None, icc: bytes | None) -> Path:
    """Write JPEG, WebP or PNG through a temporary file, keeping the colour profile."""
    fmt = PIL_FORMAT[path.suffix.lower()]
    kw: dict = {}
    if fmt == "JPEG":
        img = img.convert("L") if img.mode in ("L", "1") else flatten(img)
        kw.update(quality=quality, optimize=True, progressive=True)
    else:
        if img.mode not in ("RGB", "RGBA", "L", "LA", "P", "1") and not (fmt == "PNG" and img.mode == "I;16"):
            img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
        if fmt == "WEBP":
            kw.update(quality=quality, method=6)
        else:
            kw.update(optimize=True)
    if exif:
        kw["exif"] = exif
    profile = _icc_for(img, icc)
    if profile:
        kw["icc_profile"] = profile
    tmp = path.with_name(path.name + ".part")
    try:
        img.save(tmp, fmt, **kw)
        tmp.replace(path)
    except PermissionError:
        tmp.unlink(missing_ok=True)
        fail(f"Cannot write {path}. Choose another folder.")
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    return path


def compress(src: Path, out_dir: Path, quality: int, max_side: int, fmt_suffix: str | None,
             strip: bool) -> tuple[Path, int, int, bool]:
    """Returns (saved file, old bytes, new bytes, kept_original)."""
    from PIL import Image

    img = open_image(src)
    icc = img.info.get("icc_profile")
    had_meta = bool(img.getexif()) or "xmp" in img.info or "XML:com.adobe.xmp" in img.info
    resized = bool(max_side and max(img.size) > max_side)
    suffix = fmt_suffix or src.suffix.lower()
    if PIL_FORMAT.get(suffix) not in ("JPEG", "WEBP", "PNG"):
        suffix = ".jpg"
    if img.mode == "I" or (img.mode.startswith("I;16") and (suffix != ".png" or quality < 100 or resized)):
        img = to_8bit(img)  # before resizing: Pillow cannot resample I;16 well, and PNG palettes need 8 bits
    if resized:
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    exif = None
    if not strip:
        ex = img.getexif()
        ex[0x0112] = 1  # the pixels are already turned upright
        exif = ex.tobytes()
    if suffix == ".png" and quality < 100:
        # PNG has no quality setting; reduce to a 256-colour palette instead (good for screenshots).
        img = img.convert("RGBA").quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = unique_path(out_dir / (src.stem + suffix))
    save(img, dest, quality, exif, icc)
    old, new = src.stat().st_size, dest.stat().st_size
    if new >= old and suffix == src.suffix.lower() and not resized and not (strip and had_meta):
        # Compressing made it bigger: keep the original bytes instead (unless that would bring back
        # the camera details and location the user asked to remove).
        shutil.copyfile(src, dest)
        return dest, old, old, True
    return dest, old, new, False
