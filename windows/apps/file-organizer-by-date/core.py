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
    return dated(path, use_exif)[0]


def dated(path: Path, use_exif: bool = True) -> tuple[datetime, str]:
    """(date, where it came from): the photo's date taken, else the file's modified date."""
    taken = taken_date(path) if use_exif else None
    if taken:
        return taken, "date taken"
    return datetime.fromtimestamp(path.stat().st_mtime), "modified"


def folder_for(dt: datetime, layout: str) -> str:
    if layout == "Year":
        return f"{dt.year}"
    if layout == "Year-Month (one level)":
        return f"{dt.year}-{dt.month:02d}"
    return f"{dt.year}/{MONTHS[dt.month - 1]}"


SKIP_NAMES = {"desktop.ini", "thumbs.db", ".ds_store"}
SKIP_EXT = {".crdownload", ".part", ".partial", ".tmp"}


def plan(src: Path, layout: str, use_exif: bool, recursive: bool) -> list[tuple[Path, str, datetime, str]]:
    """(file, target subfolder, date, date source) for every file to organize."""
    if not src.is_dir():
        fail(f"Folder not found: {src}")
    files = src.rglob("*") if recursive else src.iterdir()
    out = []
    for p in sorted(files, key=lambda x: str(x).lower()):
        try:
            if not p.is_file() or p.is_symlink() or p.name.lower() in SKIP_NAMES or p.suffix.lower() in SKIP_EXT:
                continue
            dt, source = dated(p, use_exif)
        except (OSError, ValueError, OverflowError):
            continue  # unreadable file or an impossible timestamp: leave it where it is
        out.append((p, folder_for(dt, layout), dt, source))
    return out


def apply(dest: Path, moves: list, copy: bool) -> tuple[int, int]:
    """Move or copy each file into dest/subfolder, never overwriting. Returns (done, failed)."""
    n = failed = 0
    for p, sub, *_ in moves:
        d = dest / sub
        try:
            d.mkdir(parents=True, exist_ok=True)
            target, i = d / p.name, 2
            while target.exists():
                if target.resolve() == p.resolve():
                    break
                target = d / f"{p.stem} ({i}){p.suffix}"
                i += 1
            if target.exists() and target.resolve() == p.resolve():
                continue  # already in the right folder
            (shutil.copy2 if copy else shutil.move)(str(p), str(target))
            n += 1
        except OSError:
            failed += 1
    return n, failed
