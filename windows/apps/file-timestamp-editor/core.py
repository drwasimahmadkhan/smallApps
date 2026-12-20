"""File Timestamp Editor core: set, shift or copy the modified and created dates of files.

Modified dates are changed with os.utime (the last-access time is kept). The created date exists to be
changed only on Windows, where SetFileTime is used; other systems refuse it with a clear message.
"""
from __future__ import annotations

import fnmatch
import os
import re
import stat
from datetime import datetime, timedelta
from pathlib import Path

from smallapps_win.files import split_paths
from smallapps_win.spec import fail

MOUNT_POINT = 0xA0000003
LOW, HIGH = datetime(1980, 1, 1), datetime(2099, 12, 31, 23, 59, 59)  # what FAT, ZIP and old tools can store
EPOCH_AS_FILETIME = 116444736000000000
PHOTO_EXT = {".jpg", ".jpeg", ".tif", ".tiff", ".png", ".webp"}
MAX_FILES = 20000

FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M",
           "%d/%m/%Y %I:%M %p", "%d/%m/%Y", "%d-%m-%Y %H:%M", "%d-%m-%Y", "%Y-%m-%d %I:%M %p", "%Y:%m:%d %H:%M:%S"]
UNITS = {"w": 604800, "week": 604800, "weeks": 604800, "d": 86400, "day": 86400, "days": 86400,
         "h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600, "m": 60, "min": 60, "mins": 60,
         "minute": 60, "minutes": 60, "s": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1}


def parse_when(text: str) -> datetime:
    """'2024-05-06 14:30', '06/05/2024 2:30 PM' (day first, as in Pakistan) ... -> a local date and time."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    if not t:
        fail("Enter the date and time, for example 2024-05-06 14:30.")
    for f in FORMATS:
        try:
            d = datetime.strptime(t, f)
            break
        except ValueError:
            continue
    else:
        fail(f'"{text.strip()}" is not a date. Use YYYY-MM-DD HH:MM or DD/MM/YYYY HH:MM, for example 2024-05-06 14:30.')
    if not LOW <= d <= HIGH:
        fail("Choose a date between 1980 and 2099.")
    return d


def parse_shift(text: str) -> int:
    """'+2 days', '-1d 3h', '+1:30' (hours:minutes), '-45 min' -> seconds."""
    t = (text or "").strip().lower()
    m = re.fullmatch(r"([+-])?\s*(.*)", t)
    sign, rest = (-1 if m.group(1) == "-" else 1), m.group(2).strip()
    if not rest:
        fail("Enter how much to shift by, for example +2 days or -1:30.")
    clock = re.fullmatch(r"(\d{1,6}):([0-5]\d)(?::([0-5]\d))?", rest)
    if clock:
        secs = int(clock.group(1)) * 3600 + int(clock.group(2)) * 60 + int(clock.group(3) or 0)
    else:
        secs, pos = 0, 0
        for part in re.finditer(r"\s*(\d+(?:\.\d+)?)\s*([a-z]+)\s*,?", rest):
            if part.start() != pos or part.group(2) not in UNITS:
                fail(f'"{text.strip()}" is not a shift. Use forms like +2 days, -1d 3h, +45 min or +1:30.')
            secs += float(part.group(1)) * UNITS[part.group(2)]
            pos = part.end()
        if pos != len(rest):
            fail(f'"{text.strip()}" is not a shift. Use forms like +2 days, -1d 3h, +45 min or +1:30.')
        secs = round(secs)
    if secs == 0:
        fail("The shift is zero, so nothing would change.")
    if secs > 120 * 365 * 86400:
        fail("The shift is too big (at most 120 years).")
    return sign * secs


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == MOUNT_POINT


def collect(files: str, folder: str, pattern: str, recursive: bool) -> tuple[list[Path], Path | None]:
    """Picked files and/or the matching files of a folder (links and junctions are not followed)."""
    out: list[Path] = []
    if (files or "").strip():
        out += split_paths(files, "files")
    root = None
    f = (folder or "").strip().strip('"')
    if f:
        root = Path(f)
        if not root.is_dir():
            fail(f"Folder not found: {root}")
        pats = [p.strip().lower() for p in re.split(r"[;,]+", pattern or "") if p.strip()] or ["*"]
        stack = [str(root)]
        while stack:
            here = stack.pop()
            try:
                with os.scandir(here) as it:
                    entries = sorted(it, key=lambda e: e.name.lower())
            except OSError:
                continue
            for e in entries:
                try:
                    st = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISDIR(st.st_mode):
                    if recursive and not is_link(e.path, st):
                        stack.append(e.path)
                elif stat.S_ISREG(st.st_mode) and any(fnmatch.fnmatchcase(e.name.lower(), p) for p in pats):
                    out.append(Path(e.path))
    if not (files or "").strip() and not f:
        fail("Choose some files or a folder.")
    seen, uniq = set(), []
    for p in out:
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    if not uniq:
        fail("No files match in this folder.")
    if len(uniq) > MAX_FILES:
        fail(f"That is {len(uniq):,} files. Choose a smaller folder (at most {MAX_FILES:,}).")
    return uniq, root


def created_of(st: os.stat_result) -> float | None:
    b = getattr(st, "st_birthtime", None)
    if b is None and os.name == "nt":
        b = st.st_ctime  # before Python 3.12 Windows kept the created time here
    return b


def taken_date(path: Path) -> datetime | None:
    """The photo's 'date taken' from EXIF (DateTimeOriginal, else DateTime), or None."""
    if path.suffix.lower() not in PHOTO_EXT:
        return None
    try:
        from PIL import Image

        with Image.open(path) as img:
            ex = img.getexif()
            raw = ex.get_ifd(0x8769).get(0x9003) or ex.get(0x0132)
    except Exception:
        return None
    try:
        d = datetime.strptime(str(raw).strip("\x00 ")[:19], "%Y:%m:%d %H:%M:%S")
    except (TypeError, ValueError):
        return None
    return d if LOW <= d <= HIGH else None


def win_path(path: str) -> str:
    p = os.path.abspath(path)
    if len(p) < 250 or p.startswith("\\\\?\\"):
        return p
    return "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p


def set_created(path: Path, ts: float) -> None:
    """Change the created date (Windows only)."""
    if os.name != "nt":
        raise OSError("the created date can only be changed on Windows")
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.SetFileTime.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.FILETIME),
                                ctypes.POINTER(wintypes.FILETIME), ctypes.POINTER(wintypes.FILETIME)]
    k32.SetFileTime.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL
    FILE_WRITE_ATTRIBUTES, SHARE_ALL, OPEN_EXISTING, BACKUP_SEMANTICS = 0x100, 0x7, 3, 0x02000000
    h = k32.CreateFileW(win_path(str(path)), FILE_WRITE_ATTRIBUTES, SHARE_ALL, None, OPEN_EXISTING,
                        BACKUP_SEMANTICS, None)
    if h is None or h == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        ticks = round(ts * 10_000_000) + EPOCH_AS_FILETIME
        ft = wintypes.FILETIME(ticks & 0xFFFFFFFF, ticks >> 32)
        if not k32.SetFileTime(h, ctypes.byref(ft), None, None):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        k32.CloseHandle(h)


def in_range(ts: float) -> bool:
    try:
        return LOW <= datetime.fromtimestamp(ts) <= HIGH
    except (OverflowError, OSError, ValueError):
        return False


def plan(paths: list[Path], mode: str, which: str, when: datetime | None = None, shift: int = 0) -> list[dict]:
    """One entry per file: old/new modified and created timestamps (None = not changed) and a status."""
    out = []
    for p in paths:
        e = {"path": p, "old_m": None, "old_c": None, "new_m": None, "new_c": None, "status": ""}
        out.append(e)
        try:
            st = p.stat()
        except OSError as err:
            e["status"] = f"skipped: {err.strerror or err}"
            continue
        e["old_m"], e["old_c"] = st.st_mtime, created_of(st)
        if mode == "set":
            target_m = target_c = when.timestamp()
        elif mode == "shift":
            target_m = st.st_mtime + shift
            target_c = e["old_c"] + shift if e["old_c"] is not None else None
        elif mode == "exif":
            d = taken_date(p)
            if d is None:
                e["status"] = "skipped: no photo taken date"
                continue
            target_m = target_c = d.timestamp()
        else:  # created = modified
            target_m, target_c = None, st.st_mtime
        if which in ("both", "modified") and target_m is not None:
            e["new_m"] = target_m
        if which in ("both", "created") and target_c is not None:
            e["new_c"] = target_c
        for k in ("new_m", "new_c"):
            if e[k] is not None and not in_range(e[k]):
                e["status"] = "skipped: the new date would be outside 1980 to 2099"
                e["new_m"] = e["new_c"] = None
        if e["status"]:
            continue
        same_m = e["new_m"] is None or abs(e["new_m"] - e["old_m"]) < 1e-6
        same_c = e["new_c"] is None or (e["old_c"] is not None and abs(e["new_c"] - e["old_c"]) < 1e-6)
        e["status"] = "already right" if same_m and same_c else "will change"
    return out


def apply(entries: list[dict]) -> None:
    for e in entries:
        if e["status"] != "will change":
            continue
        p = e["path"]
        try:
            if e["new_m"] is not None:
                st = p.stat()
                os.utime(p, ns=(st.st_atime_ns, round(e["new_m"] * 1_000_000) * 1000))
            if e["new_c"] is not None:
                set_created(p, e["new_c"])
            e["status"] = "changed"
        except OSError as err:
            e["status"] = f"failed: {err.strerror or err}"
