"""Find duplicate files by size, then a quick partial hash, then a full SHA-256."""
from __future__ import annotations

import csv
import hashlib
import os
import stat
import shutil
from collections import defaultdict
from pathlib import Path

from smallapps_win.spec import fail

CHUNK = 1 << 20



def is_link(path) -> bool:
    """A symlink or a Windows junction. These are never followed, so a scan cannot leave the chosen
    folder or loop (os.walk and scandir only skip symlinks; they walk into junctions)."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT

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


def walk_files(folder: Path, min_size: int = 1, skip: Path | None = None):
    """(path, size, stat) of regular files under folder, skipping links and the `skip` folder."""
    skip_key = os.path.normcase(str(skip.resolve())) if skip else None
    for dirpath, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not is_link(Path(dirpath) / d)
                   and not (skip_key and os.path.normcase(str((Path(dirpath) / d).resolve())) == skip_key)]
        for name in files:
            p = Path(dirpath) / name
            try:
                if p.is_symlink():
                    continue
                st = p.stat()
            except OSError:
                continue
            if st.st_size >= min_size:
                yield p, st.st_size, st


def find_duplicates(folders: list[Path], min_size: int = 1, skip: Path | None = None) -> list[list[Path]]:
    """Groups of identical files; each group starts with the copy to keep (shortest path)."""
    by_size: dict[int, list[Path]] = defaultdict(list)
    seen: set = set()
    for folder in folders:
        if not folder.is_dir():
            fail(f"Folder not found: {folder}")
        for p, size, st in walk_files(folder, min_size, skip):
            # The same file reached twice (overlapping folders or a hard link) is not a duplicate.
            key = (st.st_dev, st.st_ino) if st.st_ino else os.path.normcase(str(p.resolve()))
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
            groups += [(size, sorted(g, key=lambda x: (len(str(x)), str(x).lower())))
                       for g in by_full.values() if len(g) > 1]
    groups.sort(key=lambda sg: (-sg[0] * (len(sg[1]) - 1), str(sg[1][0]).lower()))
    return [g for _, g in groups]


LOG = "moved-duplicates.csv"


def move_extras(groups: list[list[Path]], target: Path) -> tuple[int, int]:
    """Keep the first file of each group; move the others to target (never deletes).

    Writes moved-duplicates.csv in the target listing where each file came from.
    Returns (moved, failed)."""
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        fail(f"Cannot create the duplicates folder {target} ({e.strerror or e}).")
    moved = failed = 0
    log_rows = []
    for g in groups:
        for p in g[1:]:
            dest = target / p.name
            i = 2
            while dest.exists():
                dest = target / f"{p.stem} ({i}){p.suffix}"
                i += 1
            try:
                shutil.move(str(p), str(dest))
            except OSError:
                failed += 1
                continue
            log_rows.append([dest.name, str(p), str(g[0])])
            moved += 1
    if log_rows:
        log = target / LOG
        new = not log.exists()
        with open(log, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["moved file", "original location", "identical copy kept at"])
            w.writerows(log_rows)
    return moved, failed
