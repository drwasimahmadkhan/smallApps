"""Image Folder Gallery Exporter core: thumbnails plus one index.html that opens in any browser.

The gallery is a folder: index.html, thumbs/ and (when copies are asked for) photos/. It works offline,
from a USB stick or uploaded to any web host. Nothing in the photo folder is changed."""
from __future__ import annotations

import html
import os
import stat
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from smallapps_win.images import IMAGE_EXT, flatten, open_image
from smallapps_win.spec import fail

MOUNT_POINT = 0xA0000003
MARKER = ".smallapps-gallery"  # marks a gallery folder so a later run never treats it as photos
COPY = ["Link to the original photos", "Copy the photos into the gallery", "Smaller copies (longest side 1600 px)"]
SORT = ["File name", "Date taken", "File date"]
MAX_PHOTOS = 5000


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == MOUNT_POINT


def _key(p) -> str:
    return os.path.normcase(os.path.abspath(p))


def find_photos(folder: Path, recursive: bool, skip: Path | None = None) -> list[Path]:
    """Image files in folder (and subfolders), never inside earlier galleries, links or the output folder."""
    out: list[Path] = []
    stack = [str(folder)]
    while stack:
        here = stack.pop()
        try:
            with os.scandir(here) as it:
                entries = sorted(it, key=lambda e: e.name.lower())
        except OSError:
            continue
        if any(e.name == MARKER for e in entries):
            continue
        subdirs = []
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if stat.S_ISDIR(st.st_mode):
                if recursive and not is_link(e.path, st) and not (skip and _key(e.path) == _key(skip)):
                    subdirs.append(e.path)
            elif stat.S_ISREG(st.st_mode) and os.path.splitext(e.name)[1].lower() in IMAGE_EXT:
                out.append(Path(e.path))
        stack.extend(reversed(subdirs))
    return out


def to_8bit(img):
    """16/32-bit grayscale scaled to 8-bit (a plain convert('RGB') turns it white)."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    if img.mode == "F":
        return img.convert("L")
    return img


def taken(img, path: Path) -> datetime:
    """EXIF date taken, else the file's modified date."""
    try:
        ex = img.getexif()
        raw = ex.get_ifd(0x8769).get(0x9003) or ex.get(0x0132)
        return datetime.strptime(str(raw).strip("\x00 ")[:19], "%Y:%m:%d %H:%M:%S")
    except Exception:
        return datetime.fromtimestamp(path.stat().st_mtime)


def shrink(img, side: int):
    from PIL import Image

    img = to_8bit(img)
    if img.mode in ("P", "1"):
        img = img.convert("RGBA" if "transparency" in img.info else "RGB")
    img = img.copy()
    img.thumbnail((side, side), Image.Resampling.LANCZOS)
    return flatten(img) if img.mode != "L" else img


def href(target: Path, gallery: Path) -> str:
    """Relative link from the gallery to a file, or a file:/// link when it is on another drive."""
    try:
        rel = os.path.relpath(target, gallery)
    except ValueError:
        return Path(os.path.abspath(target)).as_uri()
    return quote(rel.replace(os.sep, "/"))


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body{{margin:0;font-family:Segoe UI,Arial,sans-serif;background:#f6f7fb;color:#1d2433}}
header{{padding:20px 24px 8px}} h1{{margin:0;font-size:26px}} header p{{margin:4px 0 0;color:#5d6679}}
h2{{margin:18px 24px 6px;font-size:17px;color:#3554d1}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax({cell}px,1fr));gap:12px;padding:8px 24px 24px}}
figure{{margin:0;background:#fff;border:1px solid #e3e7ef;border-radius:8px;padding:8px;text-align:center}}
figure img{{max-width:100%;height:auto;border-radius:4px}}
figcaption{{font-size:12px;color:#5d6679;margin-top:6px;word-break:break-word}}
a{{color:inherit;text-decoration:none}}
</style></head><body>
<header><h1>{title}</h1><p>{summary}</p></header>
{sections}
</body></html>
"""


def page(title: str, summary: str, groups: list[tuple[str, list[dict]]], cell: int, captions: bool) -> str:
    parts = []
    for heading, cards in groups:
        if heading:
            parts.append(f"<h2>{html.escape(heading)}</h2>")
        figs = []
        for c in cards:
            cap = f"<figcaption>{html.escape(c['caption'])}</figcaption>" if captions else ""
            figs.append(f'<figure><a href="{html.escape(c["href"])}"><img src="{html.escape(c["thumb"])}" '
                        f'width="{c["w"]}" height="{c["h"]}" loading="lazy" alt="{html.escape(c["name"])}"></a>{cap}</figure>')
        parts.append('<div class="grid">\n' + "\n".join(figs) + "\n</div>")
    return PAGE.format(title=html.escape(title), summary=html.escape(summary), cell=cell, sections="\n".join(parts))
