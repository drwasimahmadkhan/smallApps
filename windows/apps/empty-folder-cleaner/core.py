"""Find (and optionally remove) folders that contain no files at any depth."""
from __future__ import annotations

import os
import stat
from pathlib import Path

from smallapps_win.spec import fail

JUNK = {"thumbs.db", "desktop.ini", ".ds_store"}



def is_link(path) -> bool:
    """A symlink or a Windows junction. These are never followed, so a scan cannot leave the chosen
    folder or loop (os.walk and scandir only skip symlinks; they walk into junctions)."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT

def find_empty(root: Path, ignore_junk: bool = True) -> list[Path]:
    """Empty folders, deepest first, never including root itself."""
    if not root.is_dir():
        fail(f"Folder not found: {root}")
    empty: set[Path] = set()
    walked = []
    for dirpath, dirs, files in os.walk(root):
        links = [d for d in dirs if is_link(Path(dirpath) / d)]
        dirs[:] = [d for d in dirs if d not in links]   # never walk into a junction: its folders are elsewhere
        walked.append((Path(dirpath), dirs, files, links))
    for p, dirs, files, links in reversed(walked):     # deepest first
        real_files = [f for f in files if not (ignore_junk and f.lower() in JUNK)]
        if real_files or links:                         # a link inside counts as content
            continue
        if all((p / d) in empty for d in dirs) and p != root:
            empty.add(p)
    return sorted(empty, key=lambda p: (-len(p.parts), str(p).lower()))


def remove(folders: list[Path]) -> tuple[int, int]:
    """Remove the folders (deepest first). Returns (removed, could not remove)."""
    removed = failed = 0
    for p in folders:  # deepest first, so parents are empty by the time we reach them
        try:
            for junk in list(p.iterdir()) if p.exists() else []:
                if junk.is_file() and junk.name.lower() in JUNK:
                    junk.unlink()
            p.rmdir()  # fails (and is skipped) if anything appeared inside meanwhile
            removed += 1
        except OSError:
            failed += 1
    return removed, failed
