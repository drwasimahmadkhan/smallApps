"""Show an image's file details and EXIF metadata, including GPS as decimal degrees."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from smallapps_win.images import size_text


def dms_to_deg(dms, ref) -> float | None:
    try:
        d, m, s = (float(x) for x in dms)
    except (TypeError, ValueError):
        return None
    deg = d + m / 60 + s / 3600
    return -deg if str(ref).upper() in ("S", "W") else deg


def clean(v) -> str:
    if isinstance(v, bytes):
        txt = v.rstrip(b"\x00")
        return txt.decode("ascii", "replace") if txt.isascii() and len(txt) < 200 else f"({len(v)} bytes)"
    if isinstance(v, tuple):
        return ", ".join(clean(x) for x in v)
    try:
        f = float(v)
        if f.is_integer() and not isinstance(v, str):
            return str(int(f))
        return str(v) if isinstance(v, str) else f"{f:.4g}"
    except (TypeError, ValueError):
        return str(v)


def read(path: Path) -> tuple[list[tuple[str, str]], list[list[str]]]:
    from PIL import ExifTags, Image, UnidentifiedImageError

    try:
        im = Image.open(path)
    except (UnidentifiedImageError, OSError) as e:
        raise ValueError(f"{path.name} is not a readable image") from e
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
        if tag == 0x927C:  # maker note: large private blob
            continue
        rows.append(["Photo", ExifTags.TAGS.get(tag, hex(tag)), clean(v)])
    gps = ex.get_ifd(0x8825)
    for tag, v in gps.items():
        rows.append(["Location", ExifTags.GPSTAGS.get(tag, hex(tag)), clean(v)])
    if gps.get(2) and gps.get(4):
        lat, lon = dms_to_deg(gps[2], gps.get(1)), dms_to_deg(gps[4], gps.get(3))
        if lat is not None and lon is not None:
            items.append(("Location", f"{lat:.6f}, {lon:.6f}"))
    taken = ex.get_ifd(0x8769).get(0x9003) or ex.get(0x0132)
    if taken:
        items.append(("Taken", str(taken)))
    if ex.get(0x0110):
        items.append(("Camera", " ".join(str(ex.get(t, "")).strip() for t in (0x010F, 0x0110)).strip()))
    return items, rows
