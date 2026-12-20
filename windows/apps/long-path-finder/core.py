"""Long Path Finder core: list files and folders whose full path is longer than a limit.

Lengths are counted the way Windows counts them (UTF-16 code units, so an emoji counts as 2) on the
path written with backslashes. Folders are read through the \\\\?\\ prefix on Windows so paths that are
already too long can still be found."""
from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

from smallapps_win.spec import fail

WINDOWS_LIMIT = 259        # MAX_PATH is 260 including the end-of-string marker
NAME_LIMIT = 255           # one file or folder name (NTFS)
MAX_ITEMS = 5_000_000


def win_len(path: str) -> int:
    return len(path.encode("utf-16-le")) // 2


def win_path(path: str) -> str:
    return path.replace("/", "\\")


def _long(p: str) -> str:
    """Let Windows read folders whose path is already over 260 characters."""
    if sys.platform == "win32" and not p.startswith("\\\\?\\"):
        p = os.path.abspath(p)
        return "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p
    return p


def _short(p: str) -> str:
    if p.startswith("\\\\?\\UNC\\"):
        return "\\\\" + p[8:]
    return p[4:] if p.startswith("\\\\?\\") else p


def _is_link(e: os.DirEntry) -> bool:
    """Symlinks and Windows junctions are listed but not followed, so a junction that points back up the
    tree cannot make the scan loop. (OneDrive "files on demand" folders are reparse points with a cloud
    tag, not junctions, and are walked normally.)"""
    try:
        st = os.lstat(e.path)
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT


def scan(folder: Path, limit: int, new_base: str = "") -> tuple[list[dict], dict]:
    """Items over the limit (longest first) and totals.

    With new_base, lengths are for the path the item would have after copying the folder into new_base."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    root = win_path(os.path.abspath(str(folder)))
    base = win_path(new_base.rstrip("\\/")) if new_base else ""
    # 'C:\Work\Project' copied into 'D:\Backup' becomes 'D:\Backup\Project\...'
    prefix_len = (win_len(base) + 1 + win_len(folder.resolve().name or "drive")) if base else win_len(root.rstrip("\\"))
    over, stats = [], {"items": 0, "longest": 0, "longest_path": "", "unreadable": 0, "long_names": 0}
    stack = [(_long(str(folder)), "")]
    while stack:
        real, rel = stack.pop()
        try:
            it = os.scandir(real)
        except OSError:
            stats["unreadable"] += 1
            continue
        with it:
            for e in it:
                sub = rel + "\\" + e.name
                length = prefix_len + win_len(sub)
                try:
                    is_dir = e.is_dir(follow_symlinks=False)
                except OSError:
                    is_dir = False
                stats["items"] += 1
                if stats["items"] > MAX_ITEMS:
                    fail(f"More than {MAX_ITEMS:,} files and folders. Choose a smaller folder.")
                shown = (base + "\\" + (folder.resolve().name or "drive") if base else root.rstrip("\\")) + sub
                if length > stats["longest"]:
                    stats["longest"], stats["longest_path"] = length, shown
                name_too_long = win_len(e.name) > NAME_LIMIT
                stats["long_names"] += name_too_long
                if length > limit or name_too_long:
                    over.append({"path": shown, "length": length, "over": max(0, length - limit),
                                 "kind": "Folder" if is_dir else "File", "name_len": win_len(e.name),
                                 "name_too_long": name_too_long})
                if is_dir and not _is_link(e):
                    stack.append((os.path.join(real, e.name), sub))
    over.sort(key=lambda r: (-r["length"], r["path"].lower()))
    return over, stats


def shorten_hint(item: dict, limit: int) -> str:
    if item["name_too_long"]:
        return f"name is {item['name_len']} characters (limit {NAME_LIMIT}); rename it"
    return f"shorten by {item['over']} character(s)"
