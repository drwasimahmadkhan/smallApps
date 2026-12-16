"""Show an image's file details and EXIF metadata, including GPS as decimal degrees."""
from __future__ import annotations

import csv
import datetime as dt
import math
from pathlib import Path

from smallapps_win.images import size_text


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
        return txt.decode("ascii", "replace") if txt.isascii() and len(txt) < 200 else f"({len(v)} bytes)"
    if isinstance(v, tuple):
        return ", ".join(clean(x) for x in v)
    try:
        f = float(v)
        if not math.isfinite(f):
            return "—"
        if f.is_integer() and not isinstance(v, str):
            return str(int(f))
        return str(v) if isinstance(v, str) else f"{f:.4g}"
    except (TypeError, ValueError):
        return str(v)


def read(path: Path, maker: bool = False) -> tuple[list[tuple[str, str]], list[list[str]]]:
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(path) as im:
            return _read(path, im, maker)
    except (UnidentifiedImageError, OSError, SyntaxError) as e:
        raise ValueError(f"{path.name} is not a readable image") from e


def _read(path: Path, im, maker: bool):
    from PIL import ExifTags

    st = path.stat()
    items = [("File", path.name), ("Format", im.format or "?"), ("Pixels", f"{im.width} × {im.height}"),
             ("Megapixels", f"{im.width * im.height / 1e6:.1f}"), ("Colour mode", im.mode),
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
        items.append(("Taken", str(taken).strip("\x00 ")))
    elif ex.get(0x0132):
        items.append(("Date in file", str(ex.get(0x0132)).strip("\x00 ")))
    if ex.get(0x0110):
        items.append(("Camera", " ".join(str(ex.get(t, "")).strip() for t in (0x010F, 0x0110)).strip()))
    return items, rows


def save_csv(items, rows, dest: Path) -> Path:
    with open(dest, "w", newline="", encoding="utf-8-sig") as f:  # BOM so Excel shows any script
        w = csv.writer(f)
        w.writerow(["Group", "Tag", "Value"])
        for k, val in items:
            w.writerow(["File", k, val])
        w.writerows(rows)
    return dest
