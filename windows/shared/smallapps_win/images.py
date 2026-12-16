"""Image helpers shared by the photo apps (built on Pillow).

Every batch app reads images from picked files and/or a folder, writes results into an
output folder and never overwrites an existing file. One bad image never stops the batch.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from .files import split_paths, unique_path
from .spec import fail

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff")
FORMATS = {"JPG": ".jpg", "PNG": ".png", "WebP": ".webp", "BMP": ".bmp", "TIFF": ".tif"}
PIL_FORMAT = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP", ".bmp": "BMP",
              ".tif": "TIFF", ".tiff": "TIFF", ".gif": "GIF", ".ico": "ICO", ".pdf": "PDF"}
FILETYPES = [("Images", " ".join("*" + e for e in IMAGE_EXT)), ("All files", "*.*")]


def collect(files: str = "", folder: str = "", recursive: bool = False) -> list[Path]:
    """Images from a ';' list of files and/or a folder, in a stable order without repeats."""
    out: list[Path] = []
    if (files or "").strip():
        out += split_paths(files, "images", suffixes=IMAGE_EXT)
    f = (folder or "").strip().strip('"')
    if f:
        d = Path(f)
        if not d.is_dir():
            fail(f"Folder not found: {d}")
        it = d.rglob("*") if recursive else d.iterdir()
        out += sorted((p for p in it if p.is_file() and p.suffix.lower() in IMAGE_EXT),
                      key=lambda p: str(p).lower())
    if not files.strip() and not f:
        fail("Choose some images or a folder of images.")
    seen, uniq = set(), []
    for p in out:
        k = str(p.resolve()).lower()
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


def flatten(img, background=(255, 255, 255)):
    """RGB copy with transparency painted on a background (for JPG/BMP output)."""
    from PIL import Image

    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, background)
        bg.paste(rgba, mask=rgba.getchannel("A"))
        return bg
    return img.convert("RGB") if img.mode != "RGB" else img


def save_image(img, path: Path, quality: int = 90, exif: bytes | None = None) -> Path:
    fmt = PIL_FORMAT[path.suffix.lower()]
    kw: dict = {}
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
        except ValueError as e:
            rows.append([p.name, f"Skipped: {e}", "", ""])
    return rows, ok


def size_text(n: float) -> str:
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024
    return ""


def make_test_image(path: Path, size=(120, 80), color=(200, 30, 30), mode="RGB", exif_orientation=None,
                    gps=False, taken: str = "2024:05:06 07:08:09") -> Path:
    """Tests only: write a small image, optionally with an EXIF orientation tag and GPS data."""
    from PIL import Image

    img = Image.new(mode, size, color if mode != "RGBA" else color + (128,))
    kw = {}
    if exif_orientation or gps:
        ex = Image.Exif()
        if exif_orientation:
            ex[0x0112] = exif_orientation
        if gps:
            ex[0x8825] = {1: "N", 2: (31.0, 30.0, 0.0), 3: "E", 4: (74.0, 20.0, 0.0)}
        ex[0x0110] = "TestCam"
        ex.get_ifd(0x8769)[0x9003] = taken
        kw["exif"] = ex.tobytes()
    img.save(path, **kw)
    return path
