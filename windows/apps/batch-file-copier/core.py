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

from smallapps_win.files import WalkStats, move_no_replace, remove_partial, unique_path, walk_files
from smallapps_win.spec import fail

EXISTS = ["Skip", "Keep both (add a number)", "Replace if the source is newer", "Replace"]
TIME_SLACK = 2.0  # FAT/exFAT USB drives store times to the nearest 2 seconds
MAX_FILES = 100000


def long_path(p: Path | str) -> str:
    """On Windows, add the \\\\?\\ prefix to paths of 250 characters or more so long paths still copy."""
    s = os.path.abspath(p)
    if os.name != "nt" or len(s) < 250 or s.startswith("\\\\?\\"):
        return s
    return "\\\\?\\UNC\\" + s[2:] if s.startswith("\\\\") else "\\\\?\\" + s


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


def find(source: Path, include: list[str], exclude: list[str], recursive: bool,
         skip: Path | None) -> tuple[list, WalkStats]:
    """([(path, relative path, size, mtime)], walk stats) of matching regular files. Links and junctions are
    never followed (counted in stats.links); unreadable folders and files are counted in stats.unreadable."""
    found = []
    stats = WalkStats()
    for p in walk_files(source, recursive=recursive, skip=[skip] if skip else (), stats=stats):
        name = p.name.lower()
        if not any(fnmatch.fnmatchcase(name, pat) for pat in include) or any(
                fnmatch.fnmatchcase(name, pat) for pat in exclude):
            continue
        try:
            st = os.stat(long_path(p))
        except OSError:
            stats.unreadable += 1
            continue
        found.append((p, os.path.relpath(p, source), st.st_size, st.st_mtime))
        if len(found) > MAX_FILES:
            fail(f"More than {MAX_FILES:,} files match. Use narrower patterns or a smaller folder.")
    return found, stats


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


def _reason(err: OSError) -> str:
    why = err.strerror or str(err)
    if isinstance(err, PermissionError):
        why += " (the file may be open in another program, or the target copy may be read-only)"
    return f"failed: {why}"


def copy_all(entries: list[dict]) -> None:
    """Copy each planned file through a temporary '.copying' file. A plain copy never replaces a file that
    appeared in the target meanwhile; only the Replace options replace."""
    for e in entries:
        if e["action"] == "skip":
            continue
        dest: Path = e["dest"]
        tmp = None
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if e["action"] == "copy" and os.path.lexists(long_path(dest)):  # appeared since the plan: never overwrite
                e["status"] = "skipped: appeared in the target meanwhile"
                continue
            tmp = unique_path(dest.with_name(dest.name + ".copying"))
            shutil.copy2(long_path(e["src"]), long_path(tmp))
            mode = os.stat(long_path(tmp)).st_mode
            read_only = not mode & stat.S_IWUSR
            if read_only:  # a read-only copy could not be tidied away or renamed over on Windows
                os.chmod(long_path(tmp), mode | stat.S_IWUSR)
            if e["action"] == "replace":
                os.replace(long_path(tmp), long_path(dest))
            else:
                try:
                    move_no_replace(Path(long_path(tmp)), Path(long_path(dest)))
                except FileExistsError:
                    remove_partial(Path(long_path(tmp)))
                    tmp = None
                    e["status"] = "skipped: appeared in the target meanwhile"
                    continue
            tmp = None
            if read_only:
                os.chmod(long_path(dest), mode)  # keep the source's read-only setting
            e["status"] = "replaced" if e["action"] == "replace" else "copied"
        except OSError as err:
            if tmp is not None:
                remove_partial(Path(long_path(tmp)))
            e["status"] = _reason(err)
