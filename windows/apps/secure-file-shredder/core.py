"""Secure File Shredder core: shred everything in a folder, with a dry run first, a typed count to confirm,
a read-back check of the last pass and a report.

How a folder is shredded:
  1. Dry run (the default): every file that would be destroyed is listed (subfolders too if chosen; links and
     junctions are never followed), with sizes and anything that would be skipped. Nothing changes.
  2. Shred now: the user types the number of files the dry run found. If the folder now holds a different
     number, nothing is done (something changed since the list was checked).
  3. Each file is overwritten pass by pass (the last pass is random bytes), each pass flushed to the disk;
     the last pass is read back and compared (SHA-256) with what was written; then the file is cut to 0
     bytes, renamed to random letters and deleted. Folders left empty are renamed and removed.
  4. Every file's outcome goes in the table and, if chosen, a CSV report.

Limits (said in the app): on SSDs, USB sticks and memory cards the drive's own controller decides where
data goes, so old blocks may survive; copies in cloud-synced folders' online history, File History, System
Restore / shadow copies, backups and the Recycle Bin are not touched; the read-back may be answered from
Windows' memory cache rather than the disk itself.
"""
from __future__ import annotations

import csv
import hashlib
import os
import secrets
import stat
from dataclasses import dataclass
from pathlib import Path

from smallapps_win.files import (WalkStats, csv_safe_cell, is_link, is_link_stat, is_write_error, move_no_replace,
                                 remove_partial, unique_path, walk_files, write_error_message)
from smallapps_win.spec import fail, human_size, number

DRY, SHRED = "Dry run: list what would be shredded", "Shred now"
ACTIONS = [DRY, SHRED]
METHODS = {
    "1 pass of random data (NIST SP 800-88 'Clear', enough for hard disks)": 1,
    "3 passes: zeros, 0xFF, random": 3,
    "7 passes: zeros and 0xFF in turn, random last": 7,
}
METHOD_NAMES = list(METHODS)
ZERO, ONE, RANDOM = "zeros", "0xFF", "random"
CHUNK = 1 << 20
MAX_FILES = 20_000
CLOUD_HINTS = ("onedrive", "dropbox", "google drive", "googledrive", "icloud", "box sync", "mega")


class HardLinked(Exception):
    """The file has other names (hard links): overwriting it would wipe those too."""


@dataclass
class Item:
    path: Path
    rel: str
    size: int
    result: str = ""
    verified: str = ""


def plan_for(method: str) -> list[str]:
    if method not in METHODS:
        fail("Choose how many times to overwrite.")
    n = METHODS[method]
    return [ZERO if i % 2 == 0 else ONE for i in range(n - 1)] + [RANDOM]


def _norm(p) -> str:
    return os.path.normcase(os.path.abspath(str(p))).rstrip("\\/")


def _inside(child, parent) -> bool:
    c, p = _norm(child), _norm(parent)
    return c == p or c.startswith(p + os.sep)


def check_folder(value: str, env: dict) -> Path:
    v = str(value or "").strip().strip('"')
    if not v:
        fail("Choose the folder to shred.")
    p = Path(v)
    if is_link(p) and os.path.lexists(p):
        fail(f"{p} is a link or junction to another place; this app never shreds through links.")
    if not p.is_dir():
        fail(f"Folder not found: {p}")
    n = _norm(p)
    if Path(n) == Path(Path(n).anchor) or n in ("", os.sep):
        fail("A whole drive cannot be shredded with this app. Choose a folder.")
    protected = [env[k] for k in ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432",
                                  "ProgramData", "APPDATA", "LOCALAPPDATA") if env.get(k)]
    homes = [env[k] for k in ("USERPROFILE", "HOME", "PUBLIC") if env.get(k)]
    for d in protected:
        if _inside(p, d) or _inside(d, p):
            fail(f"{p} is, or holds, a Windows, program or app-data folder ({d}). Shredding it could break "
                 "Windows or your programs, so it is refused.")
    for h in homes:
        if _inside(h, p):
            fail(f"{p} is a whole user folder (or holds one). Choose the folder with the files to destroy.")
    return p


def type_filter(value: str) -> set[str]:
    """'pdf, *.docx .JPG' -> {'.pdf', '.docx', '.jpg'}; empty = every file."""
    out = set()
    for part in str(value or "").replace(";", ",").replace(" ", ",").split(","):
        t = part.strip().lower().lstrip("*")
        if not t:
            continue
        if not t.startswith("."):
            t = "." + t
        if len(t) < 2 or len(t) > 20 or any(c in t[1:] for c in './\\:*?"<>|'):
            fail(f'"{part.strip()}" is not a file type. Use forms like pdf, docx, jpg.')
        out.add(t)
    return out


def scan(folder: Path, subfolders: bool, types: set[str], stats: WalkStats) -> list[Item]:
    items = []
    for p in walk_files(folder, subfolders, stats=stats):
        if types and p.suffix.lower() not in types:
            continue
        try:
            size = os.lstat(p).st_size
        except OSError:
            stats.unreadable += 1
            continue
        items.append(Item(p, p.relative_to(folder).as_posix(), size))
        if len(items) > MAX_FILES:
            fail(f"The folder has more than {MAX_FILES:,} matching files. Shred smaller folders one at a time.")
    return items


def pre_check(item: Item) -> str:
    """Why this file would be skipped ('' when it can be shredded)."""
    try:
        st = os.lstat(item.path)
    except OSError as e:
        return f"skipped: cannot be read ({e.strerror or e})"
    if is_link_stat(st) or not stat.S_ISREG(st.st_mode):
        return "skipped: not an ordinary file"
    if st.st_nlink > 1:
        return "skipped: has other names (hard links) that would be wiped too"
    if not st.st_mode & stat.S_IWRITE:
        return "skipped: read-only"
    return ""


def confirm_count(typed: str, found: int) -> None:
    if not str(typed or "").strip():
        fail(f"Run the dry run first, check the list, then type the number of files it found ({found:,} now).")
    n = number(typed, "Number of files the dry run found", minimum=0, integer=True)
    if n != found:
        fail(f"The folder now has {found:,} matching files, not {n:,}. Something changed: run the dry run again "
             "and check the list.")


def _pattern(kind: str, n: int) -> bytes:
    if kind == ZERO:
        return bytes(n)
    if kind == ONE:
        return b"\xff" * n
    return secrets.token_bytes(n)


def overwrite_and_check(path: Path, plan: list[str], chunk: int = CHUNK) -> tuple[int, bool]:
    """Overwrite every byte once per pass (flushed to disk each pass), read the last pass back and compare it
    with what was written, then cut the file to 0 bytes. Returns (size, last pass matched)."""
    fd = os.open(path, os.O_RDWR | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "r+b", buffering=0) as f:
        st = os.fstat(f.fileno())  # asked of the open file: on Windows this always has the link count
        if st.st_nlink > 1:
            raise HardLinked()
        size = st.st_size
        written = hashlib.sha256()
        for i, kind in enumerate(plan):
            last = i == len(plan) - 1
            f.seek(0)
            left = size
            while left:
                n = min(chunk, left)
                data = _pattern(kind, n)
                if last:
                    written.update(data)
                f.write(data)
                left -= n
            f.flush()
            os.fsync(f.fileno())
        f.seek(0)
        back, left = hashlib.sha256(), size
        while left:
            data = f.read(min(chunk, left))
            if not data:
                break
            back.update(data)
            left -= len(data)
        ok = left == 0 and back.digest() == written.digest()
        f.truncate(0)
        f.flush()
        os.fsync(f.fileno())
    return size, ok


def _random_name(path: Path) -> Path:
    n = max(8, min(len(path.name), 64))
    for _ in range(20):
        cand = path.with_name("".join(secrets.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(n)))
        if not os.path.lexists(cand):
            return cand
    return path


def shred_item(item: Item, plan: list[str]) -> None:
    why = pre_check(item)
    if why:
        item.result = why
        return
    try:
        item.size, ok = overwrite_and_check(item.path, plan)
    except HardLinked:
        item.result = "skipped: has other names (hard links) that would be wiped too"
        return
    except PermissionError:
        item.result = "skipped: in use by another program or no permission"
        return
    except OSError as e:
        item.result = f"skipped: could not be overwritten ({e.strerror or e})"
        return
    item.verified = "yes" if ok else "NO: the read-back did not match"
    target = _random_name(item.path)
    try:
        os.rename(item.path, target)
    except OSError:
        target = item.path
    try:
        os.unlink(target)
        item.result = "shredded" if ok else "deleted, but the last pass did not read back the same"
    except OSError as e:
        item.result = f"overwritten but NOT deleted ({e.strerror or e}); it is now an empty file named {target.name}"


def remove_empty_folders(folder: Path, include_top: bool, subfolders: bool = True) -> int:
    """Rename and remove folders below `folder` that are now empty (deepest first), never through links.
    Without subfolders only the folder itself goes, and only if it is empty."""
    removed = 0
    if not subfolders:
        try:
            empty = not any(os.scandir(folder))
        except OSError:
            empty = False
        return 1 if include_top and empty and _rm(folder) else 0

    def visit(d: Path) -> bool:
        nonlocal removed
        try:
            entries = list(os.scandir(d))
        except OSError:
            return False
        empty = True
        for e in entries:
            if is_link(e.path) or not e.is_dir(follow_symlinks=False):
                empty = False
                continue
            sub = Path(e.path)
            if visit(sub) and _rm(sub):
                removed += 1
            else:
                empty = False
        return empty

    if visit(folder) and include_top and _rm(folder):
        removed += 1
    return removed


def _rm(d: Path) -> bool:
    target = _random_name(d)
    try:
        os.rename(d, target)
    except OSError:
        target = d
    try:
        os.rmdir(target)
        return True
    except OSError:
        return False


def cloud_like(path: Path) -> bool:
    low = str(path).lower()
    return any(h in low for h in CLOUD_HINTS)


def write_report(path: Path, items: list[Item], header: list[str]) -> Path:
    """Write the CSV report to `path` (a new name: never replaces a file). Cells are made safe for Excel."""
    tmp = unique_path(path.with_name(path.name + ".part"))
    try:
        with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(header)
            for it in items:
                w.writerow([csv_safe_cell(x) for x in (it.rel, it.size, it.result, it.verified)])
        try:
            move_no_replace(tmp, path)
        except FileExistsError:
            path = unique_path(path)
            move_no_replace(tmp, path)
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(path, e) if is_write_error(e) else f"Could not write the report ({e}).")
    return path


def summary_bytes(items: list[Item], passes: int) -> str:
    total = sum(i.size for i in items)
    return f"{human_size(total)} × {passes} pass{'es' if passes > 1 else ''} = {human_size(total * passes)}"
