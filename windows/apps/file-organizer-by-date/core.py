"""Move files into Year/Month folders using the photo's taken date or the modified date."""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import fail

MONTHS = ["01-January", "02-February", "03-March", "04-April", "05-May", "06-June", "07-July",
          "08-August", "09-September", "10-October", "11-November", "12-December"]


def taken_date(path: Path) -> datetime | None:
    """EXIF DateTimeOriginal for photos, if Pillow can read it."""
    if path.suffix.lower() not in {".jpg", ".jpeg", ".tif", ".tiff", ".heic", ".png", ".webp"}:
        return None
    try:
        from PIL import Image
        with Image.open(path) as im:
            exif = im.getexif()
            raw = exif.get_ifd(0x8769).get(36867) or exif.get(306)
        if raw:
            return datetime.strptime(str(raw).strip()[:19], "%Y:%m:%d %H:%M:%S")
    except Exception:
        return None
    return None


def file_date(path: Path, use_exif: bool = True) -> datetime:
    return (taken_date(path) if use_exif else None) or datetime.fromtimestamp(path.stat().st_mtime)


def folder_for(dt: datetime, layout: str) -> str:
    if layout == "Year":
        return f"{dt.year}"
    if layout == "Year-Month (one level)":
        return f"{dt.year}-{dt.month:02d}"
    return f"{dt.year}/{MONTHS[dt.month - 1]}"


def plan(src: Path, layout: str, use_exif: bool, recursive: bool) -> list[tuple[Path, str]]:
    if not src.is_dir():
        fail("Choose a folder that exists.")
    files = src.rglob("*") if recursive else src.iterdir()
    out = []
    for p in sorted(files, key=lambda x: str(x).lower()):
        if p.is_file() and p.name.lower() not in {"desktop.ini", "thumbs.db"}:
            out.append((p, folder_for(file_date(p, use_exif), layout)))
    return out


def apply(dest: Path, moves: list[tuple[Path, str]], copy: bool) -> int:
    n = 0
    for p, sub in moves:
        d = dest / sub
        d.mkdir(parents=True, exist_ok=True)
        target, i = d / p.name, 1
        while target.exists():
            if target.resolve() == p.resolve():
                break
            target = d / f"{p.stem} ({i}){p.suffix}"
            i += 1
        if target.resolve() == p.resolve():
            continue
        (shutil.copy2 if copy else shutil.move)(str(p), str(target))
        n += 1
    return n
