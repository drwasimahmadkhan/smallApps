"""Temp Files Cleaner core: find and delete old files in temp folders, safely.

Safety rules:
- Only temp folders: the user's own temp folder (%TEMP%), the Windows temp folder (%SystemRoot%\\Temp) or
  another folder, and in every case the folder's own name must say it is a temp folder (temp, tmp, "Temp
  files"...). A drive, the user's home or the Windows folder is refused, even if %TEMP% points there.
- Only files older than the chosen number of days (counted from the later of the last change and the
  creation time), so files a program is working with right now are left alone.
- Nothing is deleted unless 'Delete them' is ticked; the default is a list of what would go.
- Links and junctions inside are never followed, so nothing outside the temp folder is touched.
- A file is looked at again just before it is deleted; if it changed meanwhile it is kept. Files in use
  cannot be deleted; they are reported, never forced.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from smallapps_win.files import WalkStats, is_link, walk_files
from smallapps_win.spec import fail, number

MINE, WINDOWS, BOTH, OTHER = ("My temp folder (%TEMP%)", "Windows temp folder (needs administrator)",
                              "Both", "Another temp folder")
CHOICES = [MINE, WINDOWS, BOTH, OTHER]
MAX_DAYS = 3650
DAY = 86400
DELETED, KEPT_CHANGED = "deleted", "kept: changed just now"


@dataclass
class Item:
    path: Path
    root: Path
    size: int
    age_days: float
    result: str = ""


def long_path(p) -> str:
    """The folder's full, real path for comparing: Windows often gives %TEMP% in short 8.3 form
    (C:\\Users\\ALIKHA~1\\AppData\\Local\\Temp), so short names are expanded (GetLongPathNameW) and links and
    junctions resolved (realpath) before two folders are compared or a folder's name is looked at."""
    s = os.path.abspath(str(p).strip().strip('"'))
    if os.name == "nt":
        try:
            import ctypes

            buf = ctypes.create_unicode_buffer(32768)
            n = ctypes.windll.kernel32.GetLongPathNameW(s, buf, len(buf))
            if 0 < n < len(buf):
                s = buf.value
        except (OSError, AttributeError, ValueError):
            pass
    try:
        s = os.path.realpath(s)
    except (OSError, ValueError):
        pass
    return s


def _norm(p) -> str:
    """Comparison key: the long, resolved path in Windows' case rules, without a trailing slash."""
    return os.path.normcase(long_path(p)).rstrip("\\/")


def known_temp(env: dict) -> dict[str, list[Path]]:
    """The user's and Windows' temp folders from environment variables."""
    mine = []
    for k in ("TEMP", "TMP"):
        if env.get(k):
            mine.append(Path(env[k]))
    if env.get("LOCALAPPDATA"):
        mine.append(Path(env["LOCALAPPDATA"]) / "Temp")
    root = env.get("SystemRoot") or env.get("SYSTEMROOT") or env.get("windir")
    win = [Path(root) / "Temp"] if root else []
    seen, out = set(), {MINE: [], WINDOWS: []}
    for key, paths in ((MINE, mine), (WINDOWS, win)):
        for p in paths:
            if _norm(p) not in seen:
                seen.add(_norm(p))
                out[key].append(p)
    return out


def looks_like_temp(p: Path) -> bool:
    """The folder's own long, real name says temp or tmp (a short name like TEMPUS~1 or a junction named Temp
    that leads to another folder does not count)."""
    name = Path(long_path(p)).name.lower()
    return "temp" in name or "tmp" in name


def safe_folder(p: Path, env: dict, known: list[Path]) -> None:
    """Refuse anything that is not a temp folder."""
    if not p.is_dir():
        fail(f"Folder not found: {p}")
    n = _norm(p)
    if p.resolve() == Path(p.resolve().anchor) or n == _norm(p.anchor or "/"):
        fail("Choose a temp folder, not a whole drive.")
    for k in ("USERPROFILE", "HOME", "SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA",
              "APPDATA"):
        if env.get(k) and n == _norm(env[k]):
            fail(f"{p} is not a temp folder. Choose a folder like %TEMP%.")
    if not looks_like_temp(p):  # also for the folders Windows names: a %TEMP% set to Documents is refused
        real = Path(long_path(p))
        where = f'"{p.name}"' if os.path.normcase(real.name) == os.path.normcase(p.name) else \
            f'"{p.name}" leads to "{real}", which'
        fail(f'{where} does not look like a temp folder (its name has no "temp" or "tmp"). '
             "To be safe this app clears only temp folders.")


def folders_for(choice: str, other: str, env: dict) -> list[Path]:
    if choice not in CHOICES:
        fail("Choose which temp folder to clear.")
    known = known_temp(env)
    all_known = known[MINE] + known[WINDOWS]
    if choice == OTHER:
        v = str(other or "").strip().strip('"')
        if not v:
            fail("Choose the temp folder to clear.")
        picked = [Path(v)]
    else:
        picked = (known[MINE][:1] if choice in (MINE, BOTH) else []) + (known[WINDOWS] if choice in (WINDOWS, BOTH)
                                                                        else [])
        if not picked:
            fail("The temp folder could not be found from Windows' settings. Choose 'Another temp folder'.")
    for p in picked:
        safe_folder(p, env, all_known)
    out, seen = [], set()
    for p in picked:
        if _norm(p) not in seen:
            seen.add(_norm(p))
            out.append(p)
    return out


def days(value) -> float:
    return number(str(value).strip() or "0", "Only files older than (days)", minimum=0, maximum=MAX_DAYS)


def newest_time(st) -> float:
    """The later of the last change and the creation time (Windows gives a file copied or unpacked into temp a
    new creation time but keeps its old last-change time, so a file just unpacked still counts as new)."""
    return max(st.st_mtime, getattr(st, "st_birthtime", 0) or 0)


def age_seconds(st, now: float) -> float:
    return now - newest_time(st)


def scan(folders: list[Path], older_days: float, now: float, stats: WalkStats) -> tuple[list[Item], int]:
    """Old files (biggest first) and the count of newer files left alone."""
    items, newer = [], 0
    for root in folders:
        for p in walk_files(root, True, stats=stats):
            try:
                st = os.stat(p, follow_symlinks=False)
            except OSError:
                stats.unreadable += 1
                continue
            age = age_seconds(st, now)
            if age >= older_days * DAY:
                items.append(Item(p, root, st.st_size, max(0.0, age) / DAY))
            else:
                newer += 1
    items.sort(key=lambda i: (-i.size, str(i.path).lower()))
    return items, newer


def delete(items: list[Item], older_days: float, now: float) -> None:
    for it in items:
        try:
            st = os.stat(it.path, follow_symlinks=False)
            if age_seconds(st, now) < older_days * DAY:
                it.result = KEPT_CHANGED
                continue
            if is_link(it.path):
                it.result = "kept: it is a link"
                continue
            os.unlink(it.path)
            it.result = DELETED
        except FileNotFoundError:
            it.result = "already gone"
        except PermissionError:
            it.result = "kept: in use or no permission"
        except OSError as e:
            it.result = f"kept: {e.strerror or e}"


def remove_empty(folders: list[Path], older_days: float, now: float, emptied: list[Path] = ()) -> int:
    """Remove empty subfolders (never the temp folder itself, never through links) that are older than the
    cut-off, or that only held old files this run deleted (deleting a file makes its folder look new)."""
    removed = 0
    roots = {_norm(r) for r in folders}
    touched: set[str] = set()
    keys: dict[str, str] = {}  # each folder's key is worked out once (long paths take a few system calls)

    def key(d) -> str:
        if str(d) not in keys:
            keys[str(d)] = _norm(d)
        return keys[str(d)]

    for f in emptied:
        for parent in Path(f).parents:
            if key(parent) in roots:
                break
            touched.add(key(parent))

    def visit(d: Path) -> bool:  # True when d is now empty
        nonlocal removed
        try:
            entries = list(os.scandir(d))
        except OSError:
            return False
        empty = True
        for e in entries:
            try:
                if is_link(e.path) or not e.is_dir(follow_symlinks=False):
                    empty = False
                    continue
            except OSError:
                empty = False
                continue
            sub = Path(e.path)
            if visit(sub):
                try:
                    if (now - os.stat(sub).st_mtime >= older_days * DAY or older_days == 0
                            or key(sub) in touched):
                        os.rmdir(sub)
                        removed += 1
                        continue
                except OSError:
                    pass
            empty = False
        return empty

    for root in folders:
        visit(root)
    return removed
