"""Remove location and camera metadata from photos.

JPG files are cleaned without re-compressing: metadata blocks are dropped from the file and
the picture data is copied byte for byte. Other formats are re-saved without metadata.
"""
from __future__ import annotations

import struct
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.images import open_image, save_image

MODES = ["Remove everything (keep the photo upright)", "Remove location only"]
GPS_IFD = 0x8825


def segments(data: bytes) -> tuple[list[tuple[int, bytes]], bytes]:
    """JPEG header segments before the image data, and the rest of the file from SOS on."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("not a JPG file")
    i, segs = 2, []
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            raise ValueError("damaged JPG header")
        marker = data[i + 1]
        if marker == 0xFF:  # fill byte
            i += 1
            continue
        if marker == 0xDA:  # start of scan: picture data follows
            return segs, data[i:]
        (length,) = struct.unpack(">H", data[i + 2:i + 4])
        segs.append((marker, data[i:i + 2 + length]))
        i += 2 + length
    raise ValueError("damaged JPG file")


def app1(payload: bytes) -> bytes:
    return b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload


def clean_jpeg(data: bytes, mode: str) -> tuple[bytes, list[str]]:
    from PIL import Image

    segs, rest = segments(data)
    out, removed = [], []
    for marker, seg in segs:
        body = seg[4:]
        if marker == 0xE1 and body.startswith(b"Exif\x00\x00"):
            import io

            ex = Image.open(io.BytesIO(data)).getexif()
            if mode == MODES[1]:
                if ex.get_ifd(GPS_IFD) or GPS_IFD in ex:
                    removed.append("location")
                ex.pop(GPS_IFD, None)
                out.append(app1(ex.tobytes()))
            else:
                removed.append("camera details")
                orient = ex.get(0x0112, 1)
                if orient not in (None, 1):
                    keep = Image.Exif()
                    keep[0x0112] = orient
                    out.append(app1(keep.tobytes()))
            continue
        if marker == 0xE1 or marker == 0xED or marker == 0xFE:
            # XMP (may hold location), Photoshop/IPTC (names, captions) and comments
            removed.append({0xE1: "XMP", 0xED: "IPTC", 0xFE: "comment"}[marker])
            continue
        out.append(seg)
    return b"\xff\xd8" + b"".join(out) + rest, sorted(set(removed))


def clean_file(src: Path, out_dir: Path, mode: str) -> tuple[Path, list[str]]:
    dest = unique_path(out_dir / src.name)
    if src.suffix.lower() in (".jpg", ".jpeg"):
        new, removed = clean_jpeg(src.read_bytes(), mode)
        tmp = dest.with_name(dest.name + ".part")
        tmp.write_bytes(new)
        tmp.replace(dest)
        return dest, removed
    img = open_image(src)  # upright, so dropping the orientation tag is safe
    exif = None
    ex = img.getexif()
    removed = ["camera details"] if ex else []
    if mode == MODES[1] and ex:
        removed = ["location"] if (GPS_IFD in ex) else []
        ex.pop(GPS_IFD, None)
        ex[0x0112] = 1
        exif = ex.tobytes()
    img.info.pop("xmp", None)
    img.info.pop("XML:com.adobe.xmp", None)
    save_image(img, dest, 95, exif)
    return dest, removed
