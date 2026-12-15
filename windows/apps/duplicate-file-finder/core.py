"""Find duplicate files by size, then a quick partial hash, then a full SHA-256."""
from __future__ import annotations

import hashlib
import os
import shutil
from collections import defaultdict
from pathlib import Path

from smallapps_win.spec import fail

CHUNK = 1 << 20


def _hash(path: Path, limit: int | None = None) -> str:
    h = hashlib.sha256()
    read = 0
    with open(path, "rb") as f:
        while True:
            block = f.read(CHUNK if limit is None else min(CHUNK, limit - read))
            if not block:
                break
            h.update(block)
            read += len(block)
            if limit is not None and read >= limit:
                break
    return h.hexdigest()


def walk_files(folder: Path, min_size: int = 1):
    for dirpath, _dirs, files in os.walk(folder):
        for name in files:
            p = Path(dirpath) / name
            try:
                if p.is_symlink():
                    continue
                size = p.stat().st_size
            except OSError:
                continue
            if size >= min_size:
                yield p, size


def find_duplicates(folders: list[Path], min_size: int = 1) -> list[list[Path]]:
    """Groups of identical files (each group sorted, oldest-path first)."""
    by_size: dict[int, list[Path]] = defaultdict(list)
    seen: set[str] = set()
    for folder in folders:
        if not folder.is_dir():
            fail(f"Folder not found: {folder}")
        for p, size in walk_files(folder, min_size):
            key = os.path.normcase(str(p.resolve()))
            if key not in seen:
                seen.add(key)
                by_size[size].append(p)
    groups: list[list[Path]] = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_quick: dict[str, list[Path]] = defaultdict(list)
        for p in paths:
            try:
                by_quick[_hash(p, 64 * 1024)].append(p)
            except OSError:
                continue
        for quick in by_quick.values():
            if len(quick) < 2:
                continue
            by_full: dict[str, list[Path]] = defaultdict(list)
            for p in quick:
                try:
                    by_full[_hash(p) if size > 64 * 1024 else "same"].append(p)
                except OSError:
                    continue
            groups += [sorted(g, key=lambda x: (len(str(x)), str(x).lower())) for g in by_full.values() if len(g) > 1]
    return sorted(groups, key=lambda g: -g[0].stat().st_size * (len(g) - 1))


def move_extras(groups: list[list[Path]], target: Path) -> int:
    """Keep the first file of each group; move the others to target (never deletes)."""
    target.mkdir(parents=True, exist_ok=True)
    moved = 0
    for g in groups:
        for p in g[1:]:
            dest = target / p.name
            i = 1
            while dest.exists():
                dest = target / f"{p.stem} ({i}){p.suffix}"
                i += 1
            shutil.move(str(p), str(dest))
            moved += 1
    return moved
