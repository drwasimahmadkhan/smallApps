"""File Hash Database core: save SHA-256 hashes of a folder, then later find changed, new, missing,
renamed and silently corrupted files.

The list is a plain CSV file (hash, size, modified time, path) so it can be read in Excel or by other tools."""
from __future__ import annotations

import csv
import fnmatch
import hashlib
import io
import os
import re
import stat
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import fail

MOUNT_POINT = 0xA0000003
MAGIC = "# smallApps File Hash Database v1"
HEADER = ["sha256", "size", "modified", "path"]
CHUNK = 1 << 20
TIME_SLACK = 2.0
MAX_FILES = 500000

UNCHANGED, CHANGED, CORRUPT, NEW, MISSING, MOVED, UNREADABLE = (
    "Unchanged", "Changed", "Changed, date not", "New", "Missing", "Moved or renamed", "Unreadable")


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == MOUNT_POINT


def key(rel: str) -> str:
    """Windows treats 'Photo.JPG' and 'photo.jpg' as the same file."""
    return rel.replace("\\", "/").casefold()


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def parse_patterns(text: str) -> list[str]:
    return [p.strip().lower() for p in re.split(r"[;,]+", text or "") if p.strip()]


def scan(folder: Path, recursive: bool, skip_names: list[str], skip_files: set[str]) -> tuple[dict, int]:
    """{key: (relative path with /, size, mtime, full path)} of regular files, and unreadable count."""
    files, errors = {}, 0
    stack = [str(folder)]
    while stack:
        here = stack.pop()
        try:
            with os.scandir(here) as it:
                entries = list(it)
        except OSError:
            errors += 1
            continue
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                errors += 1
                continue
            if stat.S_ISDIR(st.st_mode):
                if recursive and not is_link(e.path, st):
                    stack.append(e.path)
            elif stat.S_ISREG(st.st_mode):
                if os.path.normcase(os.path.abspath(e.path)) in skip_files:
                    continue
                if any(fnmatch.fnmatchcase(e.name.lower(), p) for p in skip_names):
                    continue
                rel = os.path.relpath(e.path, folder).replace("\\", "/")
                files[key(rel)] = (rel, st.st_size, st.st_mtime, e.path)
                if len(files) > MAX_FILES:
                    fail(f"More than {MAX_FILES:,} files. Choose a smaller folder.")
    return files, errors


def write_db(db: Path, folder: Path, records: list[tuple[str, int, float, str]]) -> None:
    """Write the list to a temporary file first, then swap it in, so a crash never leaves half a list."""
    buf = io.StringIO()
    buf.write(f"{MAGIC} | folder: {folder} | saved: {datetime.now():%Y-%m-%d %H:%M}\n")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(HEADER)
    for digest, size, mtime, rel in sorted(records, key=lambda r: r[3].casefold()):
        w.writerow([digest, size, f"{mtime:.3f}", rel])
    tmp = db.with_name(db.name + ".saving")
    try:
        tmp.write_text(buf.getvalue(), encoding="utf-8")
        os.replace(tmp, db)
    except OSError as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        fail(f"Cannot save the list to {db} ({e.strerror or e}). Choose another place for it.")


def read_db(db: Path) -> tuple[dict, str]:
    """{key: (sha256, size, mtime, relative path)} and the first (description) line."""
    if not db.is_file():
        fail(f"No saved list found at {db}. Save a list first.")
    try:
        text = db.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        fail(f"Cannot read {db}.")
    lines = text.splitlines()
    if not lines or not lines[0].startswith(MAGIC):
        fail("This file is not a list saved by File Hash Database.")
    out = {}
    for n, row in enumerate(csv.reader(lines[1:]), 2):
        if not row or row == HEADER:
            continue
        try:
            digest, size, mtime, rel = row
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError
            out[key(rel)] = (digest, int(size), float(mtime), rel)
        except ValueError:
            fail(f"Line {n} of the saved list is damaged. Save a new list.")
    return out, lines[0]


def build(files: dict) -> tuple[list, list]:
    """Hash every file: (records for the list, [(relative path, reason)] that could not be read)."""
    records, bad = [], []
    for rel, size, mtime, full in files.values():
        try:
            records.append((sha256(full), size, mtime, rel))
        except OSError as e:
            bad.append((rel, e.strerror or str(e)))
    return records, bad


def check(saved: dict, files: dict, quick: bool = False) -> list[tuple]:
    """Rows (status, path, detail, size, saved mtime, current mtime)."""
    rows, new_hashes = [], {}
    for k, (rel, size, mtime, full) in files.items():
        old = saved.get(k)
        if old and quick and old[1] == size and abs(old[2] - mtime) <= TIME_SLACK:
            rows.append((UNCHANGED, rel, "size and date match (quick check)", size, old[2], mtime))
            continue
        try:
            digest = sha256(full)
        except OSError as e:
            rows.append((UNREADABLE, rel, e.strerror or str(e), size, old[2] if old else None, mtime))
            continue
        if not old:
            new_hashes.setdefault(digest, []).append((rel, size, mtime))
        elif digest == old[0]:
            detail = "same content" + (", date changed" if abs(old[2] - mtime) > TIME_SLACK else "")
            rows.append((UNCHANGED, rel, detail, size, old[2], mtime))
        elif abs(old[2] - mtime) <= TIME_SLACK and old[1] == size:
            rows.append((CORRUPT, rel, "content changed but size and date did not: possible disk damage or "
                         "tampering", size, old[2], mtime))
        else:
            rows.append((CHANGED, rel, f"size {old[1]:,} -> {size:,} bytes" if old[1] != size else "content edited",
                         size, old[2], mtime))
    for k, (digest, size, mtime, rel) in saved.items():
        if k in files:
            continue
        moved = new_hashes.get(digest)
        if moved:
            to_rel, to_size, to_mtime = moved.pop(0)
            rows.append((MOVED, to_rel, f"was {rel}", to_size, mtime, to_mtime))
        else:
            rows.append((MISSING, rel, "deleted or moved out of the folder", size, mtime, None))
    for group in new_hashes.values():
        for rel, size, mtime in group:
            rows.append((NEW, rel, "not in the saved list", size, None, mtime))
    order = {CORRUPT: 0, CHANGED: 1, MISSING: 2, MOVED: 3, NEW: 4, UNREADABLE: 5, UNCHANGED: 6}
    rows.sort(key=lambda r: (order[r[0]], r[1].casefold()))
    return rows
