"""Folder Size Analyzer: total size of each subfolder, largest first."""
from __future__ import annotations

import os
from pathlib import Path

from smallapps_win.spec import fail


def tree_size(path: Path) -> tuple[int, int]:
    """(bytes, file count) of everything under path; unreadable items are skipped."""
    total = count = 0
    stack = [path]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for e in it:
                    try:
                        if e.is_symlink():
                            continue
                        if e.is_dir(follow_symlinks=False):
                            stack.append(Path(e.path))
                        else:
                            total += e.stat(follow_symlinks=False).st_size
                            count += 1
                    except OSError:
                        continue
        except OSError:
            continue
    return total, count


def analyze(folder: Path) -> list[tuple[str, int, int, bool]]:
    """Rows of (name, bytes, files, is_dir) for direct children, largest first."""
    if not folder.is_dir():
        fail("Choose a folder that exists.")
    rows = []
    loose_bytes = loose_files = 0
    for e in os.scandir(folder):
        try:
            if e.is_symlink():
                continue
            if e.is_dir(follow_symlinks=False):
                size, n = tree_size(Path(e.path))
                rows.append((e.name, size, n, True))
            else:
                loose_bytes += e.stat(follow_symlinks=False).st_size
                loose_files += 1
        except OSError:
            continue
    if loose_files:
        rows.append(("(files in this folder)", loose_bytes, loose_files, False))
    return sorted(rows, key=lambda r: -r[1])
