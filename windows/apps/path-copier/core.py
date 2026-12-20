"""Path Copier core: turn a selection of files into a list of paths in the form you need."""
from __future__ import annotations

import fnmatch
import os
import re
import stat
import time
from pathlib import Path

from smallapps_win.files import split_paths
from smallapps_win.spec import fail

MOUNT_POINT = 0xA0000003
FORMATS = ["Full path", "Full path in quotes", "File name only", "Name without extension",
           "Path relative to the folder", "Forward slashes", "File link (file:///)"]
SEPARATORS = {"One per line": "\r\n" if os.name == "nt" else "\n", "Semicolons": ";", "Commas": ", ",
              "Spaces (quoted when needed)": " "}
SORTS = ["As picked", "Name A to Z", "Folder, then name"]
MAX_PATHS = 100000


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == MOUNT_POINT


def collect(files: str, folder: str, pattern: str, recursive: bool) -> tuple[list[Path], Path | None]:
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
            subdirs = []
            for e in entries:
                try:
                    st = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISDIR(st.st_mode):
                    if recursive and not is_link(e.path, st):
                        subdirs.append(e.path)
                elif stat.S_ISREG(st.st_mode) and any(fnmatch.fnmatchcase(e.name.lower(), p) for p in pats):
                    out.append(Path(e.path))
                    if len(out) > MAX_PATHS:
                        fail(f"More than {MAX_PATHS:,} files. Choose a smaller folder or a narrower pattern.")
            stack.extend(reversed(subdirs))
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
    return uniq, root


def order(paths: list[Path], how: str) -> list[Path]:
    if how not in SORTS:
        fail("Choose how to sort the list.")
    if how == SORTS[1]:
        return sorted(paths, key=lambda p: (p.name.casefold(), str(p).casefold()))
    if how == SORTS[2]:
        return sorted(paths, key=lambda p: (str(p.parent).casefold(), p.name.casefold()))
    return list(paths)


def render(p: Path, fmt: str, base: Path | None) -> str:
    full = os.path.abspath(p)  # keeps the drive letter (resolve() would turn a mapped drive into \\server\...)
    if fmt == FORMATS[0]:
        return full
    if fmt == FORMATS[1]:
        return f'"{full}"'
    if fmt == FORMATS[2]:
        return p.name
    if fmt == FORMATS[3]:
        return p.stem
    if fmt == FORMATS[4]:
        if base is None:
            return full
        try:
            return os.path.relpath(full, os.path.abspath(base))
        except ValueError:  # another drive
            return full
    if fmt == FORMATS[5]:
        return full.replace("\\", "/")
    if fmt == FORMATS[6]:
        return Path(full).as_uri()
    fail("Choose a path format.")


def build(paths: list[Path], fmt: str, sep: str, base: Path | None) -> str:
    if fmt not in FORMATS:
        fail("Choose a path format.")
    if sep not in SEPARATORS:
        fail("Choose how to separate the paths.")
    if fmt == FORMATS[4] and base is None and paths:
        try:
            base = Path(os.path.commonpath([os.path.abspath(p.parent) for p in paths]))
        except ValueError:  # files on different drives
            base = None
    parts = [render(p, fmt, base) for p in paths]
    if sep.startswith("Spaces"):
        parts = [f'"{x}"' if " " in x and not x.startswith('"') else x for x in parts]
    return SEPARATORS[sep].join(parts)


def to_clipboard(text: str) -> bool:
    """Put text on the Windows clipboard (Unicode). Returns False where that is not possible."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes

    u32 = ctypes.WinDLL("user32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    u32.OpenClipboard.argtypes = [wintypes.HWND]
    u32.OpenClipboard.restype = wintypes.BOOL
    u32.EmptyClipboard.restype = wintypes.BOOL
    u32.CloseClipboard.restype = wintypes.BOOL
    u32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u32.SetClipboardData.restype = wintypes.HANDLE
    k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k32.GlobalAlloc.restype = wintypes.HGLOBAL
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalLock.restype = wintypes.LPVOID
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    data = text.encode("utf-16-le") + b"\0\0"
    for _ in range(20):  # another program may hold the clipboard for a moment
        if u32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return False
    try:
        u32.EmptyClipboard()
        h = k32.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
        if not h:
            return False
        ptr = k32.GlobalLock(h)
        if not ptr:
            k32.GlobalFree(h)
            return False
        ctypes.memmove(ptr, data, len(data))
        k32.GlobalUnlock(h)
        if not u32.SetClipboardData(13, h):  # CF_UNICODETEXT; the clipboard owns h from now on
            k32.GlobalFree(h)
            return False
        return True
    finally:
        u32.CloseClipboard()
