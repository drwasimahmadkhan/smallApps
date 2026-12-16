"""Remove location and camera metadata from photos.

JPG files are cleaned without re-compressing: metadata blocks are dropped from the file and
the picture data is copied byte for byte. Other formats are re-saved without metadata.
"""
from __future__ import annotations

import struct
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.images import open_image, save_image
from smallapps_win.spec import fail

MODES = ["Remove everything (keep the photo upright)", "Remove location only"]
GPS_IFD = 0x8825
ORIENTATION = 0x0112
# TIFF layout tags describe the picture itself, not the camera or the owner.
STRUCTURAL = {254, 255, 256, 257, 258, 259, 262, 266, 273, 277, 278, 279, 280, 281, 282, 283, 284, 296, 317, 318,
              319, 320, 322, 323, 324, 325, 338, 339, 340, 341, 530, 531, 532, ORIENTATION}


def found(ex) -> list[str]:
    """What an EXIF block holds, in plain words: location and/or camera details."""
    out = []
    if ex.get_ifd(GPS_IFD) or GPS_IFD in ex:
        out.append("location")
    if any(t not in STRUCTURAL and t != GPS_IFD for t in ex):
        out.append("camera details")
    return out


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

            try:
                ex = Image.open(io.BytesIO(data)).getexif()
            except Exception as e:  # noqa: BLE001 - any Pillow failure means an unreadable file
                raise ValueError("damaged JPG file") from e
            if mode == MODES[1]:
                if "location" in found(ex):
                    removed.append("location")
                ex.pop(GPS_IFD, None)
                out.append(app1(ex.tobytes()))
            else:
                removed += found(ex) or ["EXIF"]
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
    if mode not in MODES:
        fail("Choose what to remove.")
    dest = unique_path(out_dir / src.name)
    if src.suffix.lower() in (".jpg", ".jpeg"):
        new, removed = clean_jpeg(src.read_bytes(), mode)
        tmp = dest.with_name(dest.name + ".part")
        tmp.write_bytes(new)
        tmp.replace(dest)
        return dest, removed
    from PIL import Image

    img = open_image(src)  # upright, so dropping the orientation tag is safe
    exif = None
    try:
        with Image.open(src) as raw:  # the original tags (turning the picture upright drops them)
            ex = raw.getexif()
            removed = found(ex)
            if mode == MODES[1]:
                removed = [r for r in removed if r == "location"]
                keep = Image.Exif()
                for tag, value in ex.items():
                    if tag not in STRUCTURAL and tag != GPS_IFD and tag != 0x8769:
                        keep[tag] = value
                camera = dict(ex.get_ifd(0x8769))  # camera settings and date taken
                if camera:
                    keep.get_ifd(0x8769).update(camera)
                if len(keep) or camera:
                    keep[ORIENTATION] = 1
                    exif = keep.tobytes()
    except Exception:  # noqa: BLE001 - unreadable tags: save the picture with none
        removed = []
    img.info.pop("xmp", None)
    img.info.pop("XML:com.adobe.xmp", None)
    save_image(img, dest, 95, exif)
    return dest, removed
