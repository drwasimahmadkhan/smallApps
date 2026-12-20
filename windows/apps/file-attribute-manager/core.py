"""File Attribute Manager core: set or clear the read-only, hidden, system and archive flags in bulk.

On Windows the flags are changed with SetFileAttributesW (what `attrib +r -h` does). Other systems only
have a read-only setting (the write permission), so the other flags are reported as not supported there.
"""
from __future__ import annotations

import fnmatch
import os
import re
import stat
from pathlib import Path

from smallapps_win.files import is_link_stat
from smallapps_win.spec import fail

READONLY, HIDDEN, SYSTEM, ARCHIVE, NORMAL = 0x1, 0x2, 0x4, 0x20, 0x80
# Only these bits can be changed with SetFileAttributesW; others (directory, compressed, reparse point ...)
# are kept out. OneDrive's "always keep on this device" (pinned 0x80000) and "free up space" (unpinned
# 0x100000) marks are passed back as they were, so changing the hidden flag never unpins a cloud file.
SETTABLE = READONLY | HIDDEN | SYSTEM | ARCHIVE | NORMAL | 0x100 | 0x1000 | 0x2000 | 0x80000 | 0x100000
MOUNT_POINT = 0xA0000003
FLAGS = [("readonly", READONLY, "Read-only"), ("hidden", HIDDEN, "Hidden"), ("system", SYSTEM, "System"),
         ("archive", ARCHIVE, "Archive")]
CHOICES = ["Leave as is", "Set", "Clear"]
APPLY_TO = ["Files and folders", "Files only", "Folders only"]
MAX_ROWS = 20000


def attrs_of(path: str, st: os.stat_result) -> int:
    a = getattr(st, "st_file_attributes", None)
    if a is not None:
        return a
    out = HIDDEN if os.path.basename(path).startswith(".") else 0
    if not st.st_mode & stat.S_IWUSR:
        out |= READONLY
    return out


def win_path(path: str) -> str:
    """Add the \\\\?\\ prefix so paths longer than 260 characters still work."""
    p = os.path.abspath(path)
    if len(p) < 250 or p.startswith("\\\\?\\"):
        return p
    return "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p


def win_value(new: int) -> int:
    """The value given to SetFileAttributesW: only settable bits, NORMAL when none is left."""
    return (new & SETTABLE & ~NORMAL) or NORMAL


def set_attrs(path: str, old: int, new: int) -> None:
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.SetFileAttributesW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD]
        k32.SetFileAttributesW.restype = wintypes.BOOL
        if not k32.SetFileAttributesW(win_path(path), win_value(new)):
            raise ctypes.WinError(ctypes.get_last_error())
        return
    if (old ^ new) & (HIDDEN | SYSTEM | ARCHIVE):
        raise OSError("hidden, system and archive flags exist only on Windows")
    mode = os.stat(path).st_mode
    if new & READONLY:
        os.chmod(path, mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
    else:
        os.chmod(path, mode | stat.S_IWUSR)


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    """A symlink or a Windows junction; never followed and never changed."""
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return is_link_stat(st)


def flag_text(a: int) -> str:
    return "".join(letter if a & bit else "-" for bit, letter in ((READONLY, "R"), (HIDDEN, "H"), (SYSTEM, "S"),
                                                                  (ARCHIVE, "A")))


def parse_patterns(text: str) -> list[str]:
    pats = [p.strip().strip('"').lower() for p in re.split(r"[;,]+", text or "")]
    pats = [p for p in pats if p]
    for p in pats:
        if "/" in p or "\\" in p:
            fail(f'"{p}" contains a folder. Use name patterns such as *.jpg or report*.')
    return pats or ["*"]


def changes(choices: dict[str, str]) -> tuple[int, int]:
    """(bits to set, bits to clear) from {'readonly': 'Set', 'hidden': 'Clear', ...}."""
    add = remove = 0
    for key, bit, label in FLAGS:
        c = choices.get(key) or CHOICES[0]
        if c not in CHOICES:
            fail(f"Choose Leave as is, Set or Clear for {label}.")
        if c == "Set":
            add |= bit
        elif c == "Clear":
            remove |= bit
    if not add and not remove:
        fail("Choose at least one flag to set or clear.")
    return add, remove


def risky(folder: Path) -> bool:
    """True for the Windows folder, Program Files, or a whole system drive: changing flags there breaks Windows."""
    f = os.path.normcase(os.path.abspath(folder))
    for var in ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"):
        v = os.environ.get(var)
        if v:
            v = os.path.normcase(os.path.abspath(v))
            if f == v or f.startswith(v.rstrip(os.sep) + os.sep):
                return True
    return folder.resolve().parent == folder.resolve() and (folder / "Windows" / "System32").is_dir()


def plan(folder: Path, patterns: list[str], apply_to: str, add: int, remove: int, recursive: bool = True) -> dict:
    """Items whose flags would change: [(path, kind, old, new)], plus counts of matched, unchanged and unreadable."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    if apply_to not in APPLY_TO:
        fail("Choose files, folders or both.")
    if risky(folder):
        fail("Changing flags across Windows, Program Files or a whole system drive can break Windows. "
             "Choose a smaller folder, such as a USB drive or a folder of your own.")
    todo, matched, unchanged, errors, links = [], 0, 0, 0, 0
    stack = [str(folder)]
    while stack:
        here = stack.pop()
        try:
            with os.scandir(here) as it:
                entries = sorted(it, key=lambda e: e.name.lower())
        except OSError:
            errors += 1
            continue
        subdirs = []
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                errors += 1
                continue
            is_dir = stat.S_ISDIR(st.st_mode)
            if (is_dir or stat.S_ISLNK(st.st_mode)) and is_link(e.path, st):
                links += 1
                continue
            if is_dir and recursive:
                subdirs.append(e.path)
            if apply_to == APPLY_TO[1] and is_dir or apply_to == APPLY_TO[2] and not is_dir:
                continue
            if not any(fnmatch.fnmatchcase(e.name.lower(), p) for p in patterns):
                continue
            matched += 1
            old = attrs_of(e.path, st)
            new = (old | add) & ~remove
            if new == old:
                unchanged += 1
            else:
                todo.append((e.path, "Folder" if is_dir else "File", old, new))
        stack.extend(reversed(subdirs))
    todo.sort(key=lambda t: t[0].lower())
    return {"todo": todo, "matched": matched, "unchanged": unchanged, "errors": errors, "links": links}


def apply(todo: list[tuple[str, str, int, int]]) -> list[str]:
    """Change each item; returns a status per item ('changed' or 'failed: reason'). Folders are changed
    last, deepest first, so a read-only parent never blocks its children."""
    status = {}
    for path, kind, old, new in sorted(todo, key=lambda t: (t[1] == "Folder", -t[0].count(os.sep))):
        try:
            set_attrs(path, old, new)
            status[path] = "changed"
        except OSError as e:
            status[path] = f"failed: {e.strerror or e}"
    return [status[t[0]] for t in todo]
