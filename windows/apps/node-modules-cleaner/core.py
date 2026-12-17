"""Node Modules Cleaner core: find node_modules folders, how big and how long unused, and delete them.

Only a node_modules that sits next to a package.json is deleted: `npm install` brings it back from there. One without
(such as the global folder in AppData\\Roaming\\npm) holds installed tools and is only listed."""
from __future__ import annotations

import json
import os
import stat as stat_mod
from datetime import datetime
from pathlib import Path

from smallapps_win.files import is_link_stat
from smallapps_win.spec import fail

SKIP_DIRS = {".git", ".svn", ".hg"}
LOCK_FILES = ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb")


def project_name(folder: str) -> str:
    try:
        with open(os.path.join(folder, "package.json"), encoding="utf-8-sig") as f:
            name = json.load(f).get("name")
        if isinstance(name, str) and name.strip():
            return name.strip()[:80]
    except (OSError, ValueError, AttributeError):
        pass
    return os.path.basename(folder.rstrip("\\/")) or folder


def last_activity(project: str, limit: int = 20000) -> float:
    """Newest change time of the project's own files (node_modules, .git and links left out). Looks at up to
    `limit` files, so a huge project still answers quickly."""
    newest = 0.0
    seen = 0
    stack = [project]
    while stack and seen < limit:
        here = stack.pop()
        try:
            entries = list(os.scandir(long_path(here) if here == project else here))
        except OSError:
            continue
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if is_link(e.path, st):
                continue
            if stat_mod.S_ISDIR(st.st_mode):
                if e.name.lower() not in SKIP_DIRS and e.name.lower() != "node_modules":
                    stack.append(e.path)
            else:
                newest = max(newest, st.st_mtime)
                seen += 1
    return newest


def find(folder: Path) -> tuple[list[dict], int]:
    """Every top-level node_modules under folder (the ones nested inside node_modules are part of it)."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    found: list[dict] = []
    skipped = 0

    def on_error(_e):
        nonlocal skipped
        skipped += 1

    for dirpath, dirs, files in os.walk(folder, onerror=on_error):
        keep = []
        for d in sorted(dirs, key=str.lower):
            full = os.path.join(dirpath, d)
            if is_link(full):
                skipped += 1
                continue
            if d.lower() in SKIP_DIRS:
                continue
            if d.lower() == "node_modules":
                found.append({"path": full, "project": dirpath, "has_package": "package.json" in files,
                              "lock": next((f for f in LOCK_FILES if f in files), "")})
            else:
                keep.append(d)
        dirs[:] = keep
    return found, skipped


def age_days(mtime: float, now: float) -> int | None:
    if not mtime:
        return None
    return max(0, int((now - mtime) // 86400))


def when(mtime: float) -> str:
    return datetime.fromtimestamp(mtime).strftime("%Y-%m-%d") if mtime else "-"


# ---------- walking and removing without ever following links ----------

FILE_ATTRIBUTE_DIRECTORY = 0x10
IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003  # a Windows junction


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    """A symlink or a Windows junction. os.walk and scandir walk into junctions, so they are checked by hand:
    following one could count, or delete, files that live outside the chosen folder."""
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return is_link_stat(st)  # symlinks (also by their Windows tag) and junctions / mount points


def long_path(path: str) -> str:
    """On Windows, \\\\?\\ lets deep paths (common in node_modules) go past the old 260-character limit."""
    if os.name != "nt":
        return path
    p = os.path.abspath(path)
    if p.startswith("\\\\?\\"):
        return p
    return "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p


def tree_size(path: str) -> tuple[int, int]:
    """(bytes, files) of the regular files under path; links and junctions inside are not followed."""
    total = files = 0
    stack = [long_path(path)]
    while stack:
        here = stack.pop()
        try:
            entries = list(os.scandir(here))
        except OSError:
            continue
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if is_link(e.path, st):
                continue
            if stat_mod.S_ISDIR(st.st_mode):
                stack.append(e.path)
            elif stat_mod.S_ISREG(st.st_mode):
                total += st.st_size
                files += 1
    return total, files


def _unlink(p: str) -> None:
    try:
        os.unlink(p)
    except PermissionError:
        os.chmod(p, stat_mod.S_IWRITE)  # read-only files (common in .git and npm caches) need this on Windows
        os.unlink(p)


def remove_tree(path: str) -> list[str]:
    """Delete a folder and everything in it. A link or junction inside is removed as a link only: the folder
    it points to is never entered or touched. Returns the problems (empty if all went)."""
    problems: list[str] = []
    root = long_path(path)
    try:
        st = os.lstat(root)
    except OSError as e:
        return [f"{path}: {e.strerror or e}"]
    if is_link(root, st):
        return [f"{path} is a link or junction, so it was left alone"]
    order: list[str] = []
    stack = [root]
    while stack:
        here = stack.pop()
        order.append(here)
        try:
            entries = list(os.scandir(here))
        except OSError as e:
            problems.append(f"{here}: {e.strerror or e}")
            continue
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
                if is_link(e.path, st):
                    if os.name == "nt" and getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_DIRECTORY:
                        os.rmdir(e.path)   # removes the junction/directory link itself, not its target
                    else:
                        os.unlink(e.path)
                elif stat_mod.S_ISDIR(st.st_mode):
                    stack.append(e.path)
                else:
                    _unlink(e.path)
            except OSError as err:
                problems.append(f"{e.name}: {err.strerror or err}")
    file_problems = bool(problems)
    for d in reversed(order):  # deepest first
        try:
            os.rmdir(d)
        except OSError as err:
            if not file_problems:  # otherwise 'not empty' just repeats the file that could not go
                problems.append(f"{os.path.basename(d) or d}: {err.strerror or err}")
                file_problems = True
    return problems
