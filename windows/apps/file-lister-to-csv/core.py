"""File Lister to CSV core: one row per file with its size and dates, saved as a CSV Excel opens cleanly."""
from __future__ import annotations

import csv
import os
import re
import stat as stat_mod
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import fail

COLUMNS = ["Name", "Extension", "Folder", "Size (bytes)", "Size (KB)", "Modified", "Created", "Full path"]
SORTS = ["Folder and name", "Biggest first", "Newest first"]
MAX_FILES = 1_000_000
DATE = "%Y-%m-%d %H:%M:%S"  # Excel reads this as a date and time in every regional setting


JUNCTION = 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT: a Windows junction (also a mounted volume)


def is_link(entry: os.DirEntry, st: os.stat_result) -> bool:
    """A symlink or a Windows junction, from the entry's own (not followed) details. Never walked into, so a
    scan cannot leave the chosen folder or go round in a loop. DirEntry.is_junction only exists from
    Python 3.12, so the reparse tag is checked directly too."""
    return (stat_mod.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == JUNCTION or entry.is_symlink()
            or getattr(entry, "is_junction", lambda: False)())


def parse_types(text: str) -> set[str]:
    out = set()
    for part in re.split(r"[\s,;]+", text or ""):
        part = part.strip().lstrip("*").lstrip(".").lower()
        if not part:
            continue
        if not re.fullmatch(r"[a-z0-9_\-]{1,15}", part):
            fail(f'"{part}" is not a file type. Use extensions like pdf, jpg, docx.')
        out.add("." + part)
    return out


def created_time(st: os.stat_result) -> float | None:
    """Creation time where the system keeps one (Windows, macOS); None elsewhere rather than a wrong date."""
    t = getattr(st, "st_birthtime", None)
    if t is None and os.name == "nt":
        t = st.st_ctime  # before Python 3.12, st_ctime is the creation time on Windows
    return t


def collect(folder: Path, recursive: bool = True, types: set[str] | None = None) -> tuple[list[dict], int]:
    """(file records, unreadable count). Links and junctions are not followed."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    out, errors = [], 0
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
                if recursive and not is_link(e, st):
                    stack.append(Path(e.path))
                continue
            if not stat_mod.S_ISREG(st.st_mode):
                continue
            ext = os.path.splitext(e.name)[1]
            if types and ext.lower() not in types:
                continue
            rel = os.path.relpath(here, folder)
            out.append({"name": e.name, "ext": ext.lstrip(".").lower(), "folder": "" if rel == "." else rel,
                        "size": st.st_size, "mtime": st.st_mtime, "ctime": created_time(st), "path": e.path})
            if len(out) > MAX_FILES:
                fail(f"More than {MAX_FILES:,} files found. Choose a smaller folder.")
    return out, errors


def sort_records(records: list[dict], how: str) -> list[dict]:
    if how not in SORTS:
        fail("Choose how to sort the list.")
    if how == SORTS[1]:
        return sorted(records, key=lambda r: (-r["size"], r["path"].casefold()))
    if how == SORTS[2]:
        return sorted(records, key=lambda r: (-r["mtime"], r["path"].casefold()))
    return sorted(records, key=lambda r: (r["folder"].casefold(), r["name"].casefold()))


def safe_cell(text: str) -> str:
    """Excel runs a cell starting with = + - @ as a formula; a leading apostrophe makes it plain text."""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def row(r: dict) -> list:
    when = lambda t: datetime.fromtimestamp(t).strftime(DATE) if t is not None else ""  # noqa: E731
    return [safe_cell(r["name"]), r["ext"], safe_cell(r["folder"]), r["size"], round(r["size"] / 1024, 1),
            when(r["mtime"]), when(r["ctime"]), safe_cell(r["path"])]


def write_csv(records: list[dict], out: Path) -> None:
    """UTF-8 with a BOM so Excel shows Urdu and other non-English names correctly. Written to a temporary
    file first so an interrupted save never leaves half a list."""
    tmp = out.with_name(out.name + ".part")
    try:
        with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(COLUMNS)
            w.writerows(row(r) for r in records)
        tmp.replace(out)
    except OSError as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        fail(f"Could not save {out.name}: {e.strerror or e}")
