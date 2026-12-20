"""Old File Archiver core: find files not changed for N days and move them to an archive folder,
keeping their sub-folder structure. A log in the archive lets every move be put back."""
from __future__ import annotations

import csv
import fnmatch
import os
import stat
import re
import shutil
import time
from pathlib import Path

from smallapps_win.spec import fail

LOG = "archive-log.csv"
DAY = 86400
MAX_FILES = 200_000
SKIP_NAMES = {"desktop.ini", "thumbs.db", ".ds_store", LOG}
SKIP_DIRS = {"node_modules", "$recycle.bin", "system volume information"}



def is_link(path) -> bool:
    """A symlink or a Windows junction. These are never followed, so a scan cannot leave the chosen
    folder or loop (os.walk only skips symlinks; it walks into junctions)."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT

def patterns(text: str) -> list[str]:
    pats = [p.strip().lower() for p in re.split(r"[;,]", text or "*") if p.strip()] or ["*"]
    if any("/" in p or "\\" in p for p in pats):
        fail("The file pattern matches names only, for example *.docx (no folders).")
    return pats


def _key(p: Path) -> str:
    return os.path.normcase(str(p.resolve()))


def _hidden(p: Path, st: os.stat_result) -> bool:
    return p.name.startswith(".") or bool(getattr(st, "st_file_attributes", 0) & 0x6)  # hidden or system


def check_folders(folder: Path, archive: Path) -> None:
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    src = folder.resolve()
    if src == Path(src.anchor):
        fail("Choose a folder inside the drive, not the whole drive. Windows and programs keep old files on purpose.")
    arc = archive.resolve()
    if arc == src:
        fail("The archive folder must be different from the folder being archived.")
    if src.is_relative_to(arc):
        fail("The archive folder cannot be a folder that contains the folder being archived.")


def plan(folder: Path, archive: Path, days: float, pattern: str = "*", recursive: bool = True,
         hidden: bool = False, now: float | None = None) -> list[dict]:
    """Files last modified at least `days` days ago: path, rel (path inside the archive), size, age."""
    check_folders(folder, archive)
    now = time.time() if now is None else now
    pats = patterns(pattern)
    arc_key = _key(archive) if archive.exists() else None
    rows = []
    for dirpath, dirs, files in os.walk(folder):
        here = Path(dirpath)
        keep = []
        for d in sorted(dirs, key=str.lower):
            dp = here / d
            if not recursive or d.lower() in SKIP_DIRS or is_link(dp):
                continue
            if (not hidden and d.startswith(".")) or (arc_key and _key(dp) == arc_key):
                continue
            keep.append(d)
        dirs[:] = keep
        for name in sorted(files, key=str.lower):
            p = here / name
            if name.lower() in SKIP_NAMES or not any(fnmatch.fnmatchcase(name.lower(), x) for x in pats):
                continue
            try:
                if p.is_symlink():
                    continue
                st = p.stat()
            except OSError:
                continue
            if not hidden and _hidden(p, st):
                continue
            age = (now - st.st_mtime) / DAY
            if age >= days:
                rows.append({"path": p, "rel": p.relative_to(folder), "size": st.st_size, "age": age,
                             "mtime": st.st_mtime, "status": ""})
                if len(rows) > MAX_FILES:
                    fail(f"More than {MAX_FILES:,} files match. Archive a smaller folder first.")
    return rows


def move(rows: list[dict], archive: Path) -> tuple[int, int]:
    """Move into archive/<same sub-folders>; never overwrites ('name (2).ext'). Appends to the log."""
    try:
        archive.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        fail(f"Cannot create the archive folder {archive} ({e.strerror or e}).")
    moved = failed = 0
    log_rows = []
    for row in rows:
        dest = _unique(archive / row["rel"])
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(row["path"]), str(dest))   # keeps the modified date, also across drives
        except OSError as e:
            row["status"] = f"not moved: {e.strerror or e} (open in another program?)"
            failed += 1
            continue
        row["status"] = "moved"
        log_rows.append([str(dest.relative_to(archive)), str(row["path"]), time.strftime("%Y-%m-%d %H:%M")])
        moved += 1
    if log_rows:
        log = archive / LOG
        new = not log.exists()
        with open(log, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["file in archive", "original location", "archived on"])
            w.writerows(log_rows)
    return moved, failed


def restore(archive: Path) -> tuple[int, list[str]]:
    log = archive / LOG
    if not log.is_file():
        fail(f"There is no {LOG} in {archive}, so there is nothing to put back.")
    try:
        with open(log, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))[1:]
    except (OSError, csv.Error, UnicodeDecodeError):
        fail(f"{LOG} could not be read.")
    done, problems, keep = 0, [], []
    for r in rows:
        if len(r) < 2:
            continue
        here, back = archive / r[0], Path(r[1])
        if not here.is_file():
            continue
        if back.exists():
            problems.append(f"{back}: a file with that name exists again")
            keep.append(r)
            continue
        try:
            back.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(here), str(back))
            done += 1
        except OSError as e:
            problems.append(f"{here}: {e.strerror or e}")
            keep.append(r)
    with open(log, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file in archive", "original location", "archived on"])
        w.writerows(keep)
    return done, problems


def _unique(p: Path) -> Path:
    cand, i = p, 2
    while cand.exists():
        cand = p.with_name(f"{p.stem} ({i}){p.suffix}")
        i += 1
    return cand
