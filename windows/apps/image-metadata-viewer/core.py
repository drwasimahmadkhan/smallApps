"""Show an image's file details and EXIF metadata, including GPS as decimal degrees."""
from __future__ import annotations

import csv
import datetime as dt
import math
import re
from pathlib import Path

from smallapps_win.files import is_write_error, remove_partial, write_error_message
from smallapps_win.images import size_text
from smallapps_win.spec import fail

_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]+")


def dms_to_deg(dms, ref) -> float | None:
    try:
        d, m, s = (float(x) for x in dms)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    deg = d + m / 60 + s / 3600
    if not math.isfinite(deg):
        return None  # a 0/0 value written by some phones
    return -deg if str(ref).strip("\x00 ").upper() in ("S", "W") else deg


def clean(v) -> str:
    if isinstance(v, bytes):
        txt = v.rstrip(b"\x00")
        if txt.isascii() and len(txt) < 200:
            # UserComment is stored as b"ASCII\0\0\0hello": show "ASCII hello", not invisible characters
            return _CONTROL.sub(" ", txt.decode("ascii")).strip()
        return f"({len(v)} bytes)"
    if isinstance(v, str):
        return _CONTROL.sub(" ", v).strip()  # many cameras end their text with NUL bytes
    if isinstance(v, tuple):
        return ", ".join(clean(x) for x in v)
    try:
        f = float(v)
        if not math.isfinite(f):
            return "—"
        if f.is_integer():
            return str(int(f))
        return f"{f:.4g}"
    except (TypeError, ValueError, ZeroDivisionError):
        return str(v)


ORIENTATION = {1: "normal", 2: "mirrored", 3: "upside down (rotate 180°)", 4: "mirrored and upside down",
               5: "mirrored, rotate 90° clockwise", 6: "rotate 90° clockwise to view",
               7: "mirrored, rotate 90° anticlockwise", 8: "rotate 90° anticlockwise to view"}


def exif_time(v) -> str:
    """'2024:05:06 07:08:09' (how EXIF writes it) -> '2024-05-06 07:08:09', the same way as Modified."""
    t = clean(v)
    m = re.fullmatch(r"(\d{4}):(\d{2}):(\d{2})(.*)", t)
    return f"{m[1]}-{m[2]}-{m[3]}{m[4]}" if m else t


def read(path: Path, maker: bool = False) -> tuple[list[tuple[str, str]], list[list[str]]]:
    from PIL import Image, UnidentifiedImageError

    # Only the header is read (pixels are never decoded), so a very large scan or panorama is safe to look at:
    # Pillow's "decompression bomb" size guard is lifted just while the file is open.
    limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = None
    try:
        with Image.open(path) as im:
            return _read(path, im, maker)
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as e:
        raise ValueError(f"{path.name} is not a readable image") from e
    finally:
        Image.MAX_IMAGE_PIXELS = limit


def megapixels(w: int, h: int) -> str:
    """A 12 MP photo shows one decimal (12.2); a small picture is not shown as a misleading 0.0."""
    mp = w * h / 1e6
    if mp >= 0.1:
        return f"{mp:.1f}"
    if mp >= 0.001:
        return f"{mp:.3f}".rstrip("0").rstrip(".")
    return "under 0.001"


def _read(path: Path, im, maker: bool):
    from PIL import ExifTags

    st = path.stat()
    items = [("File", path.name), ("Format", im.format or "?"), ("Pixels", f"{im.width} × {im.height}"),
             ("Megapixels", megapixels(im.width, im.height)), ("Colour mode", im.mode),
             ("File size", size_text(st.st_size)),
             ("Modified", dt.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"))]
    ex = im.getexif()
    rows = []
    for tag, v in ex.items():
        if tag in (0x8769, 0x8825):
            continue
        rows.append(["Image", ExifTags.TAGS.get(tag, hex(tag)), clean(v)])
    for tag, v in ex.get_ifd(0x8769).items():
        if tag == 0x927C and not maker:  # maker note: large private blob
            continue
        rows.append(["Photo", ExifTags.TAGS.get(tag, hex(tag)), clean(v)])
    gps = ex.get_ifd(0x8825)
    for tag, v in gps.items():
        rows.append(["Location", ExifTags.GPSTAGS.get(tag, hex(tag)), clean(v)])
    if gps.get(2) and gps.get(4):
        lat, lon = dms_to_deg(gps[2], gps.get(1)), dms_to_deg(gps[4], gps.get(3))
        if lat is not None and lon is not None and abs(lat) <= 90 and abs(lon) <= 180:
            items.append(("Location", f"{lat:.6f}, {lon:.6f}"))
            try:
                alt = float(gps[6])
                if math.isfinite(alt):
                    below = gps.get(5) in (1, b"\x01")
                    items.append(("Altitude", f"{-alt if below else alt:.0f} m"))
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                pass
    taken = ex.get_ifd(0x8769).get(0x9003)
    if taken:
        items.append(("Taken", exif_time(taken)))
    elif ex.get(0x0132):
        items.append(("Date in file", exif_time(ex.get(0x0132))))
    turn = ex.get(0x0112)
    if turn in ORIENTATION and turn != 1:
        # the pixels are stored turned; viewers (and the other smallApps photo apps) turn them upright
        upright = f" (upright {im.height} × {im.width})" if turn >= 5 else ""
        items.append(("Orientation", f"{turn}: {ORIENTATION[turn]}{upright}"))
    if ex.get(0x0110):
        items.append(("Camera", " ".join(clean(ex.get(t, "")) for t in (0x010F, 0x0110)).strip()))
    return items, rows


def cell(value) -> str:
    """Text as written to the CSV. EXIF text is written by whoever made the file, so a value that starts with
    = + - or @ gets a leading ' so Excel shows it instead of running it as a formula (plain negative numbers
    such as -33.868 or -12 m stay as they are)."""
    t = str(value)
    if t[:1] in ("=", "+", "@") or (t[:1] == "-" and not re.fullmatch(r"-[\d.,\s-]*\d( m)?", t)):
        return "'" + t
    return t


def save_csv(items, rows, dest: Path) -> Path:
    tmp = dest.with_name(dest.name + ".part")
    try:
        with open(tmp, "w", newline="", encoding="utf-8-sig") as f:  # BOM so Excel shows any script
            w = csv.writer(f)
            w.writerow(["Group", "Tag", "Value"])
            for k, val in items:
                w.writerow(["File", k, cell(val)])
            w.writerows([[g, t, cell(val)] for g, t, val in rows])
        tmp.replace(dest)
    except BaseException as e:
        remove_partial(tmp)
        if is_write_error(e):  # no permission, disk full, path too long: plain words
            fail(write_error_message(dest, e))
        raise
    return dest
