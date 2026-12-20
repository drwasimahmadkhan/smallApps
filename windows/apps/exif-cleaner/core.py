"""Remove location and camera metadata from photos.

JPG files are cleaned without re-compressing: metadata blocks are dropped from the file and
the picture data is copied byte for byte. Other formats are re-saved without metadata.
"""
from __future__ import annotations

import os
import re
import stat as stat_mod
import struct
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.images import open_image, save_image
from smallapps_win.spec import fail

OUT_NAMES = re.compile(r"cleaned( \(\d+\))?", re.I)  # folders earlier runs made
XMP_TAG, IPTC_TAG, PHOTOSHOP_TAG = 700, 33723, 34377  # TIFF tags that hold XMP (may include GPS) and IPTC (places)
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


def image_end(data: bytes, i: int = 0) -> int:
    """Index just after the EOI marker of the picture whose first scan starts at data[i] (an SOS marker).
    Phones append more pictures after EOI (MPF depth maps and previews), each with its own EXIF and GPS."""
    n = len(data)
    while i + 1 < n:
        if data[i] != 0xFF:
            return n  # damaged: keep the rest rather than guess
        marker = data[i + 1]
        if marker == 0xD9:
            return i + 2
        if marker == 0xFF:
            i += 1
            continue
        if 0xD0 <= marker <= 0xD7 or marker == 0x01:
            i += 2
            continue
        if i + 4 > n:
            return n
        (length,) = struct.unpack(">H", data[i + 2:i + 4])
        i += 2 + length
        if marker == 0xDA:  # entropy-coded data: 0xFF is followed only by 00, a restart marker or fill bytes
            while True:
                j = data.find(b"\xff", i)
                if j < 0 or j + 1 >= n:
                    return n
                nxt = data[j + 1]
                if nxt == 0x00 or 0xD0 <= nxt <= 0xD7:
                    i = j + 2
                elif nxt == 0xFF:
                    i = j + 1
                else:
                    i = j
                    break
    return n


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
        if marker == 0xE2 and body.startswith(b"MPF\x00"):
            continue  # index of the extra pictures after the main one, which are dropped below
        if marker == 0xE1 or marker == 0xED or marker == 0xFE:
            # XMP (may hold location), Photoshop/IPTC (names, captions) and comments
            removed.append({0xE1: "XMP", 0xED: "IPTC", 0xFE: "comment"}[marker])
            continue
        out.append(seg)
    end = image_end(rest)
    if rest[end:].strip(b"\x00\xff \r\n\t"):
        removed.append("extra pictures inside the file" if b"\xff\xd8" in rest[end:] else "data after the picture")
    return b"\xff\xd8" + b"".join(out) + rest[:end], sorted(set(removed))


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
            extras = []  # dropped in both modes, as for JPG: XMP can hold GPS, IPTC place names
            if raw.info.get("xmp") or raw.info.get("XML:com.adobe.xmp") or XMP_TAG in ex:
                extras.append("XMP")
            if IPTC_TAG in ex or PHOTOSHOP_TAG in ex:
                extras.append("IPTC")
            if any(k not in ("XML:com.adobe.xmp",) for k in (getattr(raw, "text", None) or {})):
                extras.append("text notes")
            if mode == MODES[1]:
                removed = [r for r in removed if r == "location"] + extras
                keep = Image.Exif()
                for tag, value in ex.items():
                    if tag not in STRUCTURAL and tag not in (GPS_IFD, 0x8769, XMP_TAG, IPTC_TAG, PHOTOSHOP_TAG):
                        keep[tag] = value
                camera = dict(ex.get_ifd(0x8769))  # camera settings and date taken
                if camera:
                    keep.get_ifd(0x8769).update(camera)
                if len(keep) or camera:
                    keep[ORIENTATION] = 1
                    exif = keep.tobytes()
            else:
                removed = removed + extras
    except Exception:  # noqa: BLE001 - unreadable tags: save the picture with none
        removed = []
    img.info.pop("xmp", None)
    img.info.pop("XML:com.adobe.xmp", None)
    save_image(img, dest, 95, exif)
    return dest, removed


# ---------- choosing images without walking into junctions or earlier results ----------

def is_link(path: str) -> bool:
    """A symlink or a Windows junction (Path.rglob walks into junctions, which can reach files outside the folder
    or loop for ever)."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat_mod.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003


def collect_images(files: str, folder: str, recursive: bool, out_value: str, out_names: re.Pattern) -> tuple[list[Path], int]:
    """Images from picked files and/or a folder, like images.collect, but a recursive walk skips links/junctions,
    the chosen output folder and folders this app made on earlier runs (named by `out_names`).
    Returns (images, folders skipped)."""
    from smallapps_win.images import IMAGE_EXT, collect

    f = (folder or "").strip().strip('"')
    if not recursive or not f:
        return collect(files, folder, recursive), 0
    d = Path(f)
    if not d.is_dir():
        fail(f"Folder not found: {d}")
    picked = collect(files, "", False) if (files or "").strip() else []
    out_key = os.path.normcase(os.path.abspath(out_value.strip().strip('"'))) if (out_value or "").strip() else None
    found: list[Path] = []
    skipped = 0
    for dirpath, dirs, names in os.walk(d):
        keep = []
        for name in dirs:
            full = os.path.join(dirpath, name)
            if is_link(full) or out_names.fullmatch(name) or (out_key and os.path.normcase(os.path.abspath(full)) == out_key):
                skipped += 1
            else:
                keep.append(name)
        dirs[:] = keep
        found += [Path(dirpath) / n for n in names if os.path.splitext(n)[1].lower() in IMAGE_EXT
                  and not is_link(os.path.join(dirpath, n))]
    found.sort(key=lambda p: str(p).lower())
    seen, uniq = set(), []
    for p in picked + found:
        k = os.path.normcase(str(p.resolve()))
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    if not uniq:
        fail("No images found (JPG, PNG, WebP, BMP, GIF or TIFF).")
    return uniq, skipped
