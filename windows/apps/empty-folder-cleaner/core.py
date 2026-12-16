"""Find (and optionally remove) folders that contain no files at any depth."""
from __future__ import annotations

import os
from pathlib import Path

from smallapps_win.spec import fail

JUNK = {"thumbs.db", "desktop.ini", ".ds_store"}


def find_empty(root: Path, ignore_junk: bool = True) -> list[Path]:
    """Empty folders, deepest first, never including root itself."""
    if not root.is_dir():
        fail(f"Folder not found: {root}")
    empty: set[Path] = set()
    for dirpath, dirs, files in os.walk(root, topdown=False):
        p = Path(dirpath)
        real_files = [f for f in files if not (ignore_junk and f.lower() in JUNK)]
        if real_files:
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
