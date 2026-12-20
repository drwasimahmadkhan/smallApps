"""Recent Files Finder core: files changed within the last N days, newest first."""
from __future__ import annotations

import os
import re
import stat as stat_mod
from pathlib import Path

from smallapps_win.spec import fail

DAY = 86400
# Folders full of files that change all the time and that people rarely mean to search.
NOISY = {"$recycle.bin", "system volume information", "appdata", "node_modules", "__pycache__", ".git",
         "windows", "programdata", "$windows.~bt", "$windows.~ws", "temp", "tmp"}
HIDDEN = getattr(stat_mod, "FILE_ATTRIBUTE_HIDDEN", 2)
SYSTEM = getattr(stat_mod, "FILE_ATTRIBUTE_SYSTEM", 4)
# Skipped only straight under a drive (C:\Windows), so a project folder that happens to be called "windows"
# deeper down is still searched.
DRIVE_ONLY = {"windows", "programdata"}


JUNCTION = 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT: a Windows junction (also a mounted volume)


def is_link(entry: os.DirEntry, st: os.stat_result) -> bool:
    """A symlink or a Windows junction, from the entry's own (not followed) details. Never walked into, so a
    scan cannot leave the chosen folder or go round in a loop. DirEntry.is_junction only exists from
    Python 3.12, so the reparse tag is checked directly too."""
    return (stat_mod.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == JUNCTION or entry.is_symlink()
            or getattr(entry, "is_junction", lambda: False)())


def parse_types(text: str) -> set[str]:
    """'docx, .XLSX; pdf' -> {'.docx', '.xlsx', '.pdf'}; blank -> all files."""
    out = set()
    for part in re.split(r"[\s,;]+", text or ""):
        part = part.strip().lstrip("*").lstrip(".").lower()
        if not part:
            continue
        if not re.fullmatch(r"[a-z0-9_\-]{1,15}", part):
            fail(f'"{part}" is not a file type. Use extensions like docx, pdf, jpg.')
        out.add("." + part)
    return out


def _hidden(entry: os.DirEntry, st: os.stat_result) -> bool:
    attrs = getattr(st, "st_file_attributes", 0)
    return entry.name.startswith(".") or bool(attrs & (HIDDEN | SYSTEM))


def find_recent(folder: Path, days: float, now: float, types: set[str] | None = None, recursive: bool = True,
                skip_noisy: bool = True) -> dict:
    """Files whose modified time is within `days` x 24 hours before `now`.

    Returns {"found": [(mtime, size, path)] newest first, "scanned": n, "future": n, "errors": n,
    "skipped": hidden or system folders left out}.
    Files dated in the future (wrong clock, or copied from another time zone) are counted separately."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    cutoff = now - days * DAY
    found, scanned, future, errors, skipped = [], 0, 0, 0, 0
    stack = [folder]
    while stack:
        here = stack.pop()
        try:
            entries = list(os.scandir(here))
        except OSError:
            errors += 1
            continue
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                errors += 1
                continue
            if stat_mod.S_ISDIR(st.st_mode):
                if not recursive or is_link(e, st):
                    continue
                name = e.name.lower()
                at_drive = here.parent == here
                if skip_noisy and (_hidden(e, st) or (name in NOISY and (name not in DRIVE_ONLY or at_drive))):
                    skipped += 1
                    continue
                stack.append(Path(e.path))
                continue
            if not stat_mod.S_ISREG(st.st_mode):
                continue
            if skip_noisy and _hidden(e, st):
                continue
            if types and os.path.splitext(e.name)[1].lower() not in types:
                continue
            scanned += 1
            if st.st_mtime > now + 60:
                future += 1
                found.append((st.st_mtime, st.st_size, Path(e.path)))
            elif st.st_mtime >= cutoff:
                found.append((st.st_mtime, st.st_size, Path(e.path)))
    found.sort(key=lambda x: (-x[0], str(x[2]).lower()))
    return {"found": found, "scanned": scanned, "future": future, "errors": errors, "skipped": skipped}


def age_text(mtime: float, now: float) -> str:
    """How long ago, in words: 'in the future', 'just now', '5 minutes ago', '3 hours ago', '2 days ago'."""
    secs = now - mtime
    if secs < -60:
        return "in the future"
    if secs < 60:
        return "just now"
    if secs < 3600:
        m = int(secs // 60)
        return "1 minute ago" if m == 1 else f"{m} minutes ago"
    if secs < DAY:
        h = int(secs // 3600)
        return "1 hour ago" if h == 1 else f"{h} hours ago"
    d = int(secs // DAY)
    return "1 day ago" if d == 1 else f"{d} days ago"
