"""Font Viewer core: list the fonts in a folder (Windows: C:\\Windows\\Fonts and your own fonts), check which
of them have every letter of a sample text (for example Urdu), and draw a preview sheet of them.

Names come from each font's own name table (via Pillow/FreeType). Whether a font has a letter is read from
its character map (the 'cmap' table), so "missing" is exact, not a guess from the picture. A .ttc file holds
several fonts and each is listed. Old bitmap fonts (.fon) are listed but cannot be previewed.

Limit: without the Raqm text-shaping library, Pillow draws Urdu and Arabic letters unjoined, one by one; the
coverage check is still exact. The sheet says so when it happens.
"""
from __future__ import annotations

import mmap
import os
import struct
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.files import WalkStats, walk_files
from smallapps_win.spec import Result, fail, number

FONT_TYPES = {".ttf", ".otf", ".ttc", ".otc"}
BITMAP_TYPES = {".fon", ".fnt"}
MAX_FONTS = 5000
MAX_SHEET = 120          # fonts drawn on one picture
MAX_HEIGHT = 30000       # pixels
MAX_SAMPLE = 200
DEFAULT_SAMPLE = "The quick brown fox jumps over the lazy dog 0123456789"


@dataclass
class Face:
    path: Path
    index: int
    family: str = ""
    style: str = ""
    chars: set = field(default_factory=set)
    error: str = ""


# ---------- reading font files ----------

def _u16(b, o):
    return struct.unpack_from(">H", b, o)[0]


def _u32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def face_offsets(data: bytes) -> list[int]:
    """Where each font starts: [0] for .ttf/.otf, one offset per font for a .ttc collection."""
    if data[:4] == b"ttcf":
        n = _u32(data, 8)
        if not 0 < n <= 256:
            raise ValueError("bad collection header")
        return [_u32(data, 12 + 4 * i) for i in range(n)]
    if data[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        return [0]
    raise ValueError("not a TrueType or OpenType font")


def cmap_chars(data: bytes, offset: int) -> set[int]:
    """Every character (code point) the font at `offset` has a glyph for, from its Unicode cmap."""
    tables = {}
    for i in range(_u16(data, offset + 4)):
        rec = offset + 12 + 16 * i
        tables[data[rec:rec + 4]] = (_u32(data, rec + 8), _u32(data, rec + 12))
    if b"cmap" not in tables:
        raise ValueError("no character map")
    base = tables[b"cmap"][0]
    subs = []
    for i in range(_u16(data, base + 2)):
        rec = base + 4 + 8 * i
        subs.append((_u16(data, rec), _u16(data, rec + 2), base + _u32(data, rec + 4)))
    # best first: full Unicode (format 12), then the basic plane (format 4)
    rank = {(3, 10): 0, (0, 6): 1, (0, 4): 1, (3, 1): 2, (0, 3): 3, (0, 1): 3, (0, 0): 3, (3, 0): 4}
    for plat, enc, off in sorted(subs, key=lambda s: rank.get((s[0], s[1]), 9)):
        if (plat, enc) not in rank:
            continue
        fmt = _u16(data, off)
        if fmt == 4:
            return _format4(data, off, symbol=(plat, enc) == (3, 0))
        if fmt == 12:
            return _format12(data, off)
    raise ValueError("no Unicode character map")


def _format4(data: bytes, off: int, symbol: bool) -> set[int]:
    segs = _u16(data, off + 6) // 2
    ends = off + 14
    starts = ends + 2 * segs + 2
    deltas = starts + 2 * segs
    ranges = deltas + 2 * segs
    out: set[int] = set()
    for i in range(segs):
        end, start = _u16(data, ends + 2 * i), _u16(data, starts + 2 * i)
        delta, ro = _u16(data, deltas + 2 * i), _u16(data, ranges + 2 * i)
        if start == 0xFFFF:
            continue
        for c in range(start, end + 1):
            if ro == 0:
                g = (c + delta) & 0xFFFF
            else:
                pos = ranges + 2 * i + ro + 2 * (c - start)
                g = _u16(data, pos) if pos + 2 <= len(data) else 0
                g = (g + delta) & 0xFFFF if g else 0
            if g:
                out.add(c)
    if symbol:   # symbol fonts (Wingdings) map their letters at U+F020..; they have no real letters
        out = {c for c in out if not 0xF000 <= c <= 0xF0FF}
    return out


def _format12(data: bytes, off: int) -> set[int]:
    out: set[int] = set()
    n = _u32(data, off + 12)
    for i in range(min(n, 100000)):
        g = off + 16 + 12 * i
        a, b, glyph = _u32(data, g), _u32(data, g + 4), _u32(data, g + 8)
        if b - a > 0x110000:
            raise ValueError("bad character map")
        for c in range(a, b + 1):
            if glyph + (c - a):
                out.add(c)
    return out


def read_faces(path: Path) -> list[Face]:
    if path.suffix.lower() in BITMAP_TYPES:
        return [Face(path, 0, path.stem, "", set(), "old bitmap font: listed only")]
    try:
        with open(path, "rb") as fh:
            # mapped, not read: only the few tables needed are touched (CJK fonts can be 20 MB)
            data = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
    except (OSError, ValueError) as e:
        return [Face(path, 0, path.stem, "", set(), "cannot be read (" + (getattr(e, "strerror", None) or "empty file") + ")")]
    try:
        offsets = face_offsets(data)
    except (ValueError, struct.error) as e:
        data.close()
        return [Face(path, 0, path.stem, "", set(), f"cannot be read ({e})")]
    from PIL import ImageFont

    faces = []
    for i, off in enumerate(offsets):
        f = Face(path, i)
        try:
            f.chars = cmap_chars(data, off)
        except (ValueError, struct.error, IndexError) as e:
            f.error = f"character map unreadable ({e})"
        try:
            font = ImageFont.truetype(str(path), 12, index=i)
            f.family, f.style = (x or "" for x in font.getname())
        except (OSError, ValueError) as e:
            f.family, f.error = path.stem, f.error or f"cannot be opened ({e})"
        faces.append(f)
    data.close()
    return faces


# ---------- the app ----------

def sample_text(value) -> str:
    t = " ".join(str(value or "").split()) or DEFAULT_SAMPLE
    if len(t) > MAX_SAMPLE:
        fail(f"The sample text is too long (at most {MAX_SAMPLE} characters).")
    return t


def missing(face: Face, text: str) -> list[str]:
    """Letters of text the font has no glyph for (spaces and invisible joiners do not count)."""
    out = []
    for ch in dict.fromkeys(text):
        if ch.isspace() or unicodedata.category(ch) in ("Cf", "Cc"):
            continue
        if ord(ch) not in face.chars:
            out.append(ch)
    return out


def collect(folders: list[Path], name_filter: str) -> tuple[list[Face], WalkStats]:
    stats = WalkStats()
    files = []
    for folder in folders:
        files += [p for p in walk_files(folder, recursive=True, stats=stats)
                  if p.suffix.lower() in FONT_TYPES | BITMAP_TYPES]
    if len(files) > MAX_FONTS:
        fail(f"The folders hold {len(files):,} font files; this app looks at up to {MAX_FONTS:,}. "
             "Choose a smaller folder.")
    faces = [f for p in sorted(files, key=lambda p: p.name.lower()) for f in read_faces(p)]
    flt = name_filter.strip().lower()
    if flt:
        faces = [f for f in faces if flt in f"{f.family} {f.style} {f.path.name}".lower()]
    faces.sort(key=lambda f: (f.family.lower(), f.style.lower(), f.path.name.lower()))
    return faces, stats


def draw_sheet(faces: list[Face], text: str, size: int):
    from PIL import Image, ImageDraw, ImageFont, features

    label_font = ImageFont.load_default(14)
    row_h = int(size * 1.5) + 30
    width = 1400
    img = Image.new("RGB", (width, 20 + row_h * len(faces)), "white")
    d = ImageDraw.Draw(img)
    unjoined = False
    for i, f in enumerate(faces):
        y = 10 + i * row_h
        d.text((20, y), f"{f.family} {f.style}  ·  {f.path.name}", fill=(100, 110, 125), font=label_font)
        font = ImageFont.truetype(str(f.path), size, index=f.index)
        d.text((20, y + 22), text, fill=(17, 24, 39), font=font)
        d.line([(20, y + row_h - 4), (width - 20, y + row_h - 4)], fill=(229, 231, 235))
        if any(unicodedata.bidirectional(c) in ("R", "AL") for c in text) and not features.check("raqm"):
            unjoined = True
    return img, unjoined


def run(v: dict, folders: list[Path], out_path: Path | None) -> Result:
    if not folders:
        fail("Choose the fonts folder (on Windows: C:\\Windows\\Fonts).")
    for f in folders:
        if not f.is_dir():
            fail(f"Folder not found: {f}")
    text = sample_text(v.get("sample"))
    size = int(number(v.get("size") or 32, "Preview size", integer=True, minimum=8, maximum=200))
    faces, stats = collect(folders, str(v.get("filter") or ""))
    if not faces:
        fail("No fonts found" + (f" with \"{v.get('filter').strip()}\" in the name." if str(v.get("filter") or "").strip()
                                 else " in that folder."))
    rows, usable = [], []
    for f in faces:
        miss = missing(f, text) if not f.error or f.chars else []
        if f.error and not f.chars:
            has = f.error
        elif miss:
            has = f"missing {len(miss)}: {''.join(miss[:12])}" + ("..." if len(miss) > 12 else "")
        else:
            has = "yes"
        rows.append([f.family, f.style, f.path.name + (f" (font {f.index + 1})" if f.index else ""), has,
                     f"{len(f.chars):,}" if f.chars else ""])
        if not f.error and (not miss or not v.get("only_complete")):
            usable.append(f)
    if v.get("only_complete"):
        rows = [r for r in rows if r[3] == "yes"]
    full = sum(1 for r in rows if r[3] == "yes")
    items = [("Fonts found", f"{len(faces):,}" + (f" (in {len({f.path for f in faces}):,} files)")),
             ("Have every letter of the sample", f"{full:,}"),
             ("Sample", text)]
    note = "Missing letters come from each font's character map, so they are exact."
    if stats.links or stats.unreadable:
        note += f" {stats.links} linked folder(s) were not followed; {stats.unreadable} place(s) could not be read."
    res = Result(items=items, columns=["Family", "Style", "File", "Has every letter", "Characters"], rows=rows,
                 note=note)
    res.saved = None
    if out_path is not None:
        if not usable:
            fail("None of these fonts can be previewed" + (" with every letter of the sample." if v.get("only_complete") else "."))
        per = max(1, min(MAX_SHEET, MAX_HEIGHT // (int(size * 1.5) + 30)))
        shown = usable[:per]
        from smallapps_win.images import save_image
        img, unjoined = draw_sheet(shown, text, size)
        res.saved = save_image(img, out_path)
        items.append(("Preview sheet", str(res.saved)))
        if len(usable) > per:
            items.append(("Not on the sheet", f"{len(usable) - per:,} more fonts: type a name filter to see them"))
        if unjoined:
            res.note += (" On the sheet Urdu/Arabic letters are drawn unjoined (this Pillow has no text shaping); "
                         "Word and other programs join them properly.")
    return res


def font_folders(main: str, own: bool) -> list[Path]:
    out = []
    t = str(main or "").strip().strip('"')
    if t:
        out.append(Path(t))
    if own:
        local = os.environ.get("LOCALAPPDATA")
        if local:
            p = Path(local) / "Microsoft" / "Windows" / "Fonts"
            if p.is_dir():
                out.append(p)
    return out
