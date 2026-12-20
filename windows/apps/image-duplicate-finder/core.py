"""Find duplicate images in a folder.

Two ways to compare:
- Exact copies: the files are byte-for-byte the same (SHA-256 of the file).
- Same picture: a 64-bit "difference hash" (dHash) of each picture. The picture is turned
  upright, made grey and shrunk to 9×8 pixels; each bit says whether a pixel is brighter than
  its right-hand neighbour. Resized, re-saved (WhatsApp, JPG quality) or lightly edited copies
  differ in only a few of the 64 bits, so pictures within the chosen number of bits are grouped.
In each 'same picture' group the best copy (most pixels, then largest file, then oldest) is kept;
for exact copies the oldest file is kept.
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.images import IMAGE_EXT, flatten
from smallapps_win.spec import fail

MODES = ["Exact copies (same file)", "Same picture (also resized or re-saved copies)"]
ACTIONS = ["Only list them", "Move extra copies to a folder"]
MAX_IMAGES = 50_000
LOG = "moved from.txt"


def to_8bit(img):
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img


def dhash(img) -> int:
    from PIL import Image, ImageOps

    g = ImageOps.grayscale(flatten(to_8bit(img))).resize((9, 8), Image.Resampling.LANCZOS)
    px = list(g.tobytes())
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = (bits << 1) | (px[row * 9 + col] > px[row * 9 + col + 1])
    return bits


def open_small(path: Path):
    """(upright picture, possibly decoded at reduced size, and the photo's real upright size).
    JPEGs are decoded at 1/8 size, which is many times faster and plenty for a 9×8 hash."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        img = Image.open(path)
        w, h = img.size
        if img.getexif().get(0x0112) in (5, 6, 7, 8):  # turned a quarter: width and height swap
            w, h = h, w
        img.draft("RGB", (128, 128))
        img.load()
    except Image.DecompressionBombError as e:
        raise ValueError("image is too large to open safely") from e
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as e:
        raise ValueError(f"not a readable image ({e.__class__.__name__})") from e
    return ImageOps.exif_transpose(img), (w, h)


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan(folder: Path, recursive: bool, skip: Path | None = None) -> list[Path]:
    it = folder.rglob("*") if recursive else folder.iterdir()
    skip_r = skip.resolve() if skip and skip.exists() else None
    out = []
    for p in it:
        if p.is_file() and p.suffix.lower() in IMAGE_EXT:
            if skip_r and skip_r in p.resolve().parents:
                continue
            out.append(p)
    if len(out) > MAX_IMAGES:
        fail(f"Found {len(out):,} images; scan at most {MAX_IMAGES:,} at a time (pick a smaller folder).")
    return sorted(out, key=lambda p: str(p).lower())


class Info:
    def __init__(self, path: Path):
        st = path.stat()
        self.path, self.size, self.mtime = path, st.st_size, st.st_mtime
        self.w = self.h = 0
        self.hash = None

    @property
    def rank(self):
        return (-(self.w * self.h), -self.size, self.mtime, str(self.path).lower())


def exact_groups(paths: list[Path]) -> tuple[list[list[Info]], list[tuple[Path, str]]]:
    by_size: dict[int, list[Info]] = {}
    bad = []
    for p in paths:
        try:
            i = Info(p)
        except OSError as e:
            bad.append((p, e.strerror or str(e)))
            continue
        if i.size:
            by_size.setdefault(i.size, []).append(i)
    groups = []
    for same in by_size.values():
        if len(same) < 2:
            continue
        by_hash: dict[str, list[Info]] = {}
        for i in same:
            try:
                by_hash.setdefault(sha256(i.path), []).append(i)
            except OSError as e:
                bad.append((i.path, e.strerror or str(e)))
        groups += [g for g in by_hash.values() if len(g) > 1]
    for g in groups:
        for i in g:
            try:
                i.w, i.h = open_small(i.path)[1]
            except ValueError:  # the size is only shown
                pass
        g.sort(key=lambda i: (i.mtime, str(i.path).lower()))
    return sorted(groups, key=lambda g: str(g[0].path).lower()), bad


def similar_groups(paths: list[Path], max_bits: int) -> tuple[list[list[Info]], list[tuple[Path, str]]]:
    import numpy as np

    infos, bad = [], []
    for p in paths:
        try:
            i = Info(p)
            img, (i.w, i.h) = open_small(p)
            i.hash = dhash(img)
        except (OSError, ValueError) as e:
            bad.append((p, str(e)))
            continue
        infos.append(i)
    n = len(infos)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    hashes = np.array([i.hash for i in infos], dtype=np.uint64)
    for a in range(n - 1):
        d = np.bitwise_count(hashes[a + 1:] ^ hashes[a])
        for off in np.nonzero(d <= max_bits)[0]:
            ra, rb = find(a), find(a + 1 + int(off))
            if ra != rb:
                parent[rb] = ra
    buckets: dict[int, list[Info]] = {}
    for k, i in enumerate(infos):
        buckets.setdefault(find(k), []).append(i)
    groups = [sorted(g, key=lambda i: i.rank) for g in buckets.values() if len(g) > 1]
    return sorted(groups, key=lambda g: str(g[0].path).lower()), bad


def move_extras(groups: list[list[Info]], target: Path) -> tuple[int, list[tuple[Path, str]]]:
    """Move every copy except the first of each group into target. Never overwrites; logs origins."""
    target.mkdir(parents=True, exist_ok=True)
    moved, failed, log = 0, [], []
    for g in groups:
        for i in g[1:]:
            dest = unique_path(target / i.path.name)
            try:
                shutil.move(str(i.path), str(dest))
            except OSError as e:
                failed.append((i.path, e.strerror or str(e)))
                continue
            moved += 1
            log.append(f"{dest.name}\t{i.path}")
    if log:
        with open(target / LOG, "a", encoding="utf-8") as f:
            f.write("\n".join(log) + "\n")
    return moved, failed
