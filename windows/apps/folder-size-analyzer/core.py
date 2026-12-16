"""Folder Size Analyzer: total size of each subfolder, largest first."""
from __future__ import annotations

import os
from pathlib import Path

from smallapps_win.spec import fail


def tree_size(path: Path) -> tuple[int, int, int]:
    """(bytes, file count, unreadable items) of everything under path; links are not followed."""
    total = count = skipped = 0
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
                        skipped += 1
        except OSError:
            skipped += 1
    return total, count, skipped


def analyze(folder: Path) -> tuple[list[tuple[str, int, int, bool]], int]:
    """Rows of (name, bytes, files, is_dir) for direct children, largest first, and the unreadable count."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    rows = []
    loose_bytes = loose_files = skipped = 0
    try:
        entries = list(os.scandir(folder))
    except OSError as e:
        fail(f"Cannot read {folder} ({e.strerror or e}).")
    for e in entries:
        try:
            if e.is_symlink():
                continue
            if e.is_dir(follow_symlinks=False):
                size, n, bad = tree_size(Path(e.path))
                skipped += bad
                rows.append((e.name, size, n, True))
            else:
                loose_bytes += e.stat(follow_symlinks=False).st_size
                loose_files += 1
        except OSError:
            skipped += 1
    if loose_files:
        rows.append(("(files in this folder)", loose_bytes, loose_files, False))
    return sorted(rows, key=lambda r: (-r[1], r[0].lower())), skipped


def order(rows: list, by: str) -> list:
    if by == "File count":
        return sorted(rows, key=lambda r: (-r[2], -r[1], r[0].lower()))
    if by == "Name":
        return sorted(rows, key=lambda r: r[0].lower())
    return sorted(rows, key=lambda r: (-r[1], r[0].lower()))
