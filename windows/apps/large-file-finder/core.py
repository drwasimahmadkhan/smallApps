"""Large File Finder: the N biggest files under a folder."""
from __future__ import annotations

import heapq
import os
import re
import stat as stat_mod
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import fail


def parse_types(text: str) -> set[str]:
    """'mp4, .MKV; iso' -> {'.mp4', '.mkv', '.iso'}; blank -> empty set (all types)."""
    out = set()
    for part in re.split(r"[\s,;]+", text or ""):
        part = part.strip().lstrip("*").lstrip(".").lower()
        if not part:
            continue
        if not re.fullmatch(r"[a-z0-9_\-]{1,15}", part):
            fail(f'"{part}" is not a file type. Use extensions like mp4, iso, zip.')
        out.add("." + part)
    return out


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    """A symlink or a Windows junction. Never followed: os.walk skips symlinks but walks into junctions,
    so a junction (or a loop of them) would count files outside the chosen folder, or the same files twice."""
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)
    except OSError:
        return True
    return stat_mod.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT


def largest(folder: Path, top: int = 50, min_bytes: int = 0, types: set[str] | None = None, stats: dict | None = None):
    """(top files as (size, path, mtime) biggest first, files scanned, bytes scanned).

    If `stats` is given it receives 'unreadable' (folders/files that could not be read) and 'links' (skipped)."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    heap: list[tuple[int, str, float]] = []
    scanned = scanned_bytes = unreadable = links = 0

    def on_error(_err):
        nonlocal unreadable
        unreadable += 1

    for dirpath, dirs, files in os.walk(folder, onerror=on_error):
        keep = []
        for d in dirs:
            if is_link(os.path.join(dirpath, d)):
                links += 1
            else:
                keep.append(d)
        dirs[:] = keep
        for name in files:
            p = os.path.join(dirpath, name)
            try:
                st = os.stat(p, follow_symlinks=False)
            except OSError:
                unreadable += 1
                continue
            if not stat_mod.S_ISREG(st.st_mode):
                continue  # links and special files
            if types and os.path.splitext(name)[1].lower() not in types:
                continue
            scanned += 1
            scanned_bytes += st.st_size
            if st.st_size < min_bytes:
                continue
            item = (st.st_size, p, st.st_mtime)
            if len(heap) < top:
                heapq.heappush(heap, item)
            elif item > heap[0]:
                heapq.heapreplace(heap, item)
    if stats is not None:
        stats.update(unreadable=unreadable, links=links)
    return [(s, Path(p), m) for s, p, m in sorted(heap, reverse=True)], scanned, scanned_bytes


def age_text(mtime: float, now: float | None = None) -> str:
    days = int(((now if now is not None else datetime.now().timestamp()) - mtime) // 86400)
    if days < 0:
        return "in the future (clock was wrong)"
    if days < 1:
        return "today"
    if days < 60:
        return "1 day ago" if days == 1 else f"{days} days ago"
    if days < 730:
        return f"{days // 30} months ago"
    return f"{days // 365} years ago"
