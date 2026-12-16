"""Batch File Copier core: copy the files that match name patterns from a folder tree to a target folder.

Nothing is ever overwritten unless the user chose a Replace option; each copy goes to a temporary
'.copying' file first, so a failed copy never leaves a half-written file under the real name."""
from __future__ import annotations

import fnmatch
import os
import re
import shutil
import stat
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.spec import fail

MOUNT_POINT = 0xA0000003
EXISTS = ["Skip", "Keep both (add a number)", "Replace if the source is newer", "Replace"]
TIME_SLACK = 2.0  # FAT/exFAT USB drives store times to the nearest 2 seconds
MAX_FILES = 100000


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == MOUNT_POINT


def parse_patterns(text: str, label: str, default: list[str]) -> list[str]:
    pats = [p.strip().strip('"').lower() for p in re.split(r"[;,\n]+", text or "")]
    pats = [p for p in pats if p]
    for p in pats:
        if "/" in p or "\\" in p:
            fail(f'"{p}" in {label} contains a folder. Use name patterns such as *.pdf or invoice*.')
        if len(p) > 100:
            fail(f"A pattern in {label} is too long.")
    return pats or default


def _key(p: Path) -> str:
    return os.path.normcase(os.path.abspath(p))


def _inside(child: Path, parent: Path) -> bool:
    c, p = _key(child), _key(parent)
    return c == p or c.startswith(p.rstrip(os.sep) + os.sep)


def find(source: Path, include: list[str], exclude: list[str], recursive: bool, skip: Path | None) -> tuple[list, int]:
    """([(path, relative path, size, mtime)], unreadable) of matching regular files, links not followed."""
    found, errors = [], 0
    stack = [str(source)]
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
            if stat.S_ISDIR(st.st_mode):
                if recursive and not is_link(e.path, st) and not (skip and _inside(Path(e.path), skip)):
                    subdirs.append(e.path)
                continue
            if not stat.S_ISREG(st.st_mode):
                continue
            name = e.name.lower()
            if any(fnmatch.fnmatchcase(name, p) for p in include) and not any(
                    fnmatch.fnmatchcase(name, p) for p in exclude):
                found.append((Path(e.path), os.path.relpath(e.path, source), st.st_size, st.st_mtime))
                if len(found) > MAX_FILES:
                    fail(f"More than {MAX_FILES:,} files match. Use narrower patterns or a smaller folder.")
        stack.extend(reversed(subdirs))
    return found, errors


def _numbered(dest: Path, taken: set[str]) -> Path:
    n = 2
    cand = dest
    while cand.exists() or _key(cand) in taken:
        cand = dest.with_name(f"{dest.stem} ({n}){dest.suffix}")
        n += 1
    return cand


def plan(found: list, target: Path, keep_structure: bool, exists: str) -> list[dict]:
    """Decide each file's destination and whether it is copied ('copy', 'replace') or skipped."""
    if exists not in EXISTS:
        fail("Choose what to do when a file is already in the target.")
    taken: dict[str, str] = {}
    out = []
    for src, rel, size, mtime in found:
        dest = target / (rel if keep_structure else src.name)
        e = {"src": src, "rel": rel, "size": size, "dest": dest, "action": "copy", "status": "will copy"}
        out.append(e)
        k = _key(dest)
        if k in taken:  # two source files with the same name in a flat copy
            if exists == EXISTS[1]:
                e["dest"] = _numbered(dest, set(taken))
                e["status"] = "will copy (renamed)"
            else:
                e["action"], e["status"] = "skip", f"skipped: same name as {taken[k]}"
                continue
        elif dest.exists() or dest.is_symlink():
            if not dest.is_file() or dest.is_symlink():
                e["action"], e["status"] = "skip", "skipped: a folder or link has this name in the target"
                continue
            if exists == EXISTS[0]:
                e["action"], e["status"] = "skip", "skipped: already in the target"
                continue
            if exists == EXISTS[1]:
                e["dest"] = _numbered(dest, set(taken))
                e["status"] = "will copy (renamed)"
            elif exists == EXISTS[2]:
                try:
                    newer = mtime > dest.stat().st_mtime + TIME_SLACK
                except OSError:
                    newer = False
                if not newer:
                    e["action"], e["status"] = "skip", "skipped: the target copy is as new or newer"
                    continue
                e["action"], e["status"] = "replace", "will replace (source is newer)"
            else:
                e["action"], e["status"] = "replace", "will replace"
        taken[_key(e["dest"])] = rel
    return out


def copy_all(entries: list[dict]) -> None:
    for e in entries:
        if e["action"] == "skip":
            continue
        dest: Path = e["dest"]
        tmp = None
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = unique_path(dest.with_name(dest.name + ".copying"))
            if e["action"] == "copy" and dest.exists():  # appeared since the plan: never overwrite
                e["status"] = "skipped: appeared in the target meanwhile"
                continue
            shutil.copy2(e["src"], tmp)
            os.replace(tmp, dest)
            e["status"] = "replaced" if e["action"] == "replace" else "copied"
        except OSError as err:
            if tmp is not None:
                try:
                    tmp.unlink()
                except OSError:
                    pass
            e["status"] = f"failed: {err.strerror or err}"
