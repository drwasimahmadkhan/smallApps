"""Photo Deduplicator (visual) core: find near-duplicate photos (burst shots, retakes, edited or resized
copies) and keep the sharpest one of each set.

How photos are compared: each photo gets a 64-bit "perceptual hash" (pHash). The photo is turned upright,
made grey and shrunk to 32x32 pixels; a 2-D cosine transform (the maths inside JPEG) is taken and the 8x8
lowest-frequency values are compared with their median, one bit each. Photos whose hashes differ in only a few
of the 64 bits look alike, if their overall brightness is also close (a hash alone cannot tell a black frame
from a white one). Each photo joins the first set whose first photo is within the allowed difference
(and, if a time window is given, was taken within that many seconds), so a long series of slowly changing
photos is not chained into one huge set.

Which photo is kept: the sharpest. Sharpness is the variance of the Laplacian (how strongly each pixel differs
from its four neighbours) on the photo scaled to 512 pixels on its longer side (up or down), so a small copy cannot
look sharper only because it has fewer pixels. A shaken or out-of-focus shot has softer edges and a lower value. Ties go to the photo with
more pixels, then the larger file.
"""
from __future__ import annotations

import csv
import os
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.images import flatten, to_8bit
from smallapps_win.spec import fail

ACTIONS = ["Only list them", "Move the other photos of each set to a folder"]
MAX_PHOTOS = 20_000
LOG = "moved photos.csv"
SHARP_SIDE = 512
MAX_BRIGHT_DIFF = 48   # grey levels; a hash says nothing about overall brightness (a black and a white frame
                       # can hash alike), so photos must also be about as bright to count as alike


@dataclass
class Photo:
    path: Path
    hash: int
    sharpness: float
    w: int
    h: int
    size: int
    taken: datetime | None
    bright: float = 0.0        # mean grey level 0-255


# ---------- maths (pure numpy, testable by hand) ----------

def laplacian_variance(gray) -> float:
    """Variance of the 4-neighbour Laplacian over the inner pixels of a 2-D array (0 for a flat picture)."""
    import numpy as np

    a = np.asarray(gray, dtype=np.float64)
    if a.ndim != 2 or a.shape[0] < 3 or a.shape[1] < 3:
        return 0.0
    lap = a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:] - 4 * a[1:-1, 1:-1]
    return float(lap.var())


def _dct_matrix(n: int = 32):
    import numpy as np

    k = np.arange(n)[:, None]
    i = np.arange(n)[None, :]
    m = np.cos(np.pi * (2 * i + 1) * k / (2 * n)) * np.sqrt(2 / n)
    m[0] /= np.sqrt(2)
    return m


def phash_bits(gray32) -> int:
    """64-bit perceptual hash of a 32x32 grey array (first bit = top-left low frequency)."""
    import numpy as np

    a = np.asarray(gray32, dtype=np.float64)
    if a.shape != (32, 32):
        raise ValueError("pHash needs a 32x32 picture")
    c = _dct_matrix(32)
    low = np.round((c @ a @ c.T)[:8, :8].ravel(), 6)  # rounding removes float noise on flat pictures
    med = np.median(low)
    bits = 0
    for v in low:
        bits = (bits << 1) | int(v > med)
    return bits


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


# ---------- reading photos ----------

def taken_time(img) -> datetime | None:
    try:
        ex = img.getexif()
        raw = ex.get_ifd(0x8769).get(0x9003) or ex.get(0x0132)
        return datetime.strptime(str(raw).strip("\x00 ")[:19], "%Y:%m:%d %H:%M:%S") if raw else None
    except (ValueError, TypeError, AttributeError, OSError):
        return None


def read_photo(path: Path) -> Photo:
    """Hash, sharpness, size and date taken of one photo. ValueError when it cannot be read."""
    import numpy as np
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        size = path.stat().st_size
        img = Image.open(path)
        w, h = img.size
        if img.getexif().get(0x0112) in (5, 6, 7, 8):
            w, h = h, w
        when = taken_time(img)
        img.draft("RGB", (SHARP_SIDE * 2, SHARP_SIDE * 2))  # JPEGs decode at a smaller size: much faster
        img.load()
        img = ImageOps.exif_transpose(img)
    except Image.DecompressionBombError as e:
        raise ValueError("image is too large to open safely") from e
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as e:
        raise ValueError(f"not a readable image ({e.__class__.__name__})") from e
    gray = ImageOps.grayscale(flatten(to_8bit(img)))
    # every photo is scaled (up or down) to the same longer side, so a small copy cannot look sharper only
    # because it has fewer pixels
    gw, gh = gray.size
    k = SHARP_SIDE / max(gw, gh)
    small = gray.resize((max(1, round(gw * k)), max(1, round(gh * k))), Image.Resampling.BILINEAR)
    h32 = gray.resize((32, 32), Image.Resampling.LANCZOS)
    arr = np.asarray(small)
    return Photo(path, phash_bits(np.asarray(h32)), laplacian_variance(arr), w, h, size, when, float(arr.mean()))


# ---------- grouping ----------

def group(photos: list[Photo], max_bits: int, window_s: float = 0) -> list[list[Photo]]:
    """Sets of look-alike photos (2 or more), the sharpest first. Photos are taken in date order (then name);
    each joins the first set whose first photo is within max_bits (and window_s seconds, when both dates are
    known and window_s > 0). The comparison with every set's first photo is done at once with numpy, so
    thousands of photos take seconds, not hours."""
    import numpy as np

    order = sorted(photos, key=lambda p: (p.taken is None, p.taken or datetime.min, str(p.path).lower()))
    lead_hash = np.zeros(len(order), dtype=np.uint64)
    lead_time = np.full(len(order), np.nan)
    lead_bright = np.zeros(len(order))
    sets: list[list[Photo]] = []
    for p in order:
        k = len(sets)
        t = p.taken.timestamp() if p.taken else np.nan
        if k:
            ok = np.bitwise_count(lead_hash[:k] ^ np.uint64(p.hash)) <= max_bits
            ok &= np.abs(lead_bright[:k] - p.bright) <= MAX_BRIGHT_DIFF
            if window_s > 0 and p.taken:
                lt = lead_time[:k]
                ok &= np.isnan(lt) | (np.abs(lt - t) <= window_s)
            hit = int(np.argmax(ok)) if ok.any() else -1
        else:
            hit = -1
        if hit >= 0:
            sets[hit].append(p)
        else:
            lead_hash[k] = np.uint64(p.hash)
            lead_time[k] = t
            lead_bright[k] = p.bright
            sets.append([p])
    out = [sorted(s, key=lambda p: (-p.sharpness, -(p.w * p.h), -p.size, str(p.path).lower()))
           for s in sets if len(s) > 1]
    out.sort(key=lambda s: (s[0].taken is None, s[0].taken or datetime.min, str(s[0].path).lower()))
    return out


def move_others(sets: list[list[Photo]], target: Path) -> tuple[int, list[tuple[Path, str]]]:
    """Move every photo but the first (sharpest) of each set into target. Never deletes or overwrites.
    A CSV log in the target lists where each photo came from."""
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        fail(f"Cannot create the folder {target} ({e.strerror or e}).")
    moved, failed, log = 0, [], []
    for s in sets:
        for p in s[1:]:
            dest = unique_path(target / p.path.name)
            try:
                shutil.move(str(p.path), str(dest))
            except OSError as e:
                failed.append((p.path, e.strerror or str(e)))
                continue
            moved += 1
            log.append([dest.name, str(p.path), str(s[0].path)])
    if log:
        path = target / LOG
        new = not path.exists()
        try:
            with open(path, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["moved photo", "came from", "sharper photo kept at"])
                w.writerows(log)
        except OSError:
            failed.append((path, "the list of moved photos could not be written"))
    return moved, failed


def sharpness_share(p: Photo, best: Photo) -> str:
    if best.sharpness <= 0:
        return "—"
    return f"{round(100 * p.sharpness / best.sharpness)}%"


def nice_time(t: datetime | None) -> str:
    return t.strftime("%Y-%m-%d %H:%M:%S") if t else ""


def same_folder(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))
