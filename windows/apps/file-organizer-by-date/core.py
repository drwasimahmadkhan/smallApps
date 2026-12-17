"""Move files into Year/Month folders using the photo's taken date or the modified date."""
from __future__ import annotations

import errno
import filecmp
import os
import shutil
from datetime import datetime
from pathlib import Path

from smallapps_win.files import WalkStats, remove_partial, walk_files
from smallapps_win.spec import fail

LAYOUTS = ["Year / Month", "Year-Month (one level)", "Year"]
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
    if layout not in LAYOUTS:
        fail("Choose a folder layout: " + ", ".join(LAYOUTS) + ".")
    if layout == "Year":
        return f"{dt.year}"
    if layout == "Year-Month (one level)":
        return f"{dt.year}-{dt.month:02d}"
    return f"{dt.year}/{MONTHS[dt.month - 1]}"


SKIP_NAMES = {"desktop.ini", "thumbs.db", ".ds_store"}
SKIP_EXT = {".crdownload", ".part", ".partial", ".tmp"}


def plan(src: Path, layout: str, use_exif: bool, recursive: bool, stats: dict | None = None,
         skip: Path | None = None) -> list[tuple[Path, str, datetime, str]]:
    """(file, target subfolder, date, date source) for every file to organize. `stats` receives counts of
    'links' not followed and 'unreadable' files or folders that are left where they are. Links and junctions
    are never followed (files stored elsewhere stay put); the folder `skip` (a destination inside the source)
    is not searched."""
    if not src.is_dir():
        fail(f"Folder not found: {src}")
    if layout not in LAYOUTS:
        fail("Choose a folder layout: " + ", ".join(LAYOUTS) + ".")
    walk = WalkStats()
    st = {"links": 0, "unreadable": 0}
    out = []
    found = list(walk_files(src, recursive, skip=[skip] if skip else (), stats=walk))
    st["links"], st["unreadable"] = walk.links, walk.unreadable
    for p in sorted(found, key=lambda x: str(x).lower()):
        try:
            if p.name.lower() in SKIP_NAMES or p.suffix.lower() in SKIP_EXT or p.name.startswith("~$"):
                continue  # Windows' folder settings, unfinished downloads, Office lock files
            dt, source = dated(p, use_exif)
            sub = folder_for(dt, layout)
        except (OSError, ValueError, OverflowError):
            st["unreadable"] += 1
            continue  # unreadable file or an impossible timestamp: leave it where it is
        out.append((p, sub, dt, source))
    if stats is not None:
        stats.update(st)
    return out


def move_file(p: Path, target: Path) -> None:
    """Move p to target (which was just checked to be free). On the same drive this is a rename. To another
    drive the file is copied, and the copy is removed again if the original cannot be deleted (in use or
    read-only), so a failed move never leaves the file in two places."""
    if os.path.lexists(target):
        raise FileExistsError(errno.EEXIST, "a file with this name appeared meanwhile", str(target))
    try:
        os.rename(p, target)
        return
    except OSError as e:
        if e.errno != errno.EXDEV:
            raise
    shutil.copy2(p, target)
    try:
        os.unlink(p)
    except OSError:
        remove_partial(target)
        raise


def apply(dest: Path, moves: list, copy: bool, failures: list | None = None) -> tuple[int, int]:
    """Move or copy each file into dest/subfolder, never overwriting. Returns (done, failed); the names that
    failed are added to `failures`. When copying, a copy made by an earlier run (same name or 'name (2)',
    identical content) counts as done, so running again does not copy everything a second time."""
    n = failed = 0
    for p, sub, *_ in moves:
        d = dest / sub
        try:
            d.mkdir(parents=True, exist_ok=True)
            target, i, done = d / p.name, 2, False
            while target.exists():
                if target.resolve() == p.resolve() or (copy and filecmp.cmp(p, target, shallow=False)):
                    done = True
                    break
                target = d / f"{p.stem} ({i}){p.suffix}"
                i += 1
            if done:
                continue  # already in the right folder
            if copy:
                shutil.copy2(p, target)
            else:
                move_file(p, target)
            n += 1
        except OSError as e:
            failed += 1
            if failures is not None:
                failures.append(f"{p.name} ({e.strerror or e})")
    return n, failed
