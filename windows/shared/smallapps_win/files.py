"""File helpers shared by Windows apps: parse path lists, never overwrite, page ranges, safe folder walks."""
from __future__ import annotations

import errno
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

from .spec import fail


def split_paths(value: str, label: str = "files", must_exist: bool = True, suffixes: tuple[str, ...] = ()) -> list[Path]:
    """Paths separated by ';' or new lines (as the file picker and paste produce)."""
    parts = [p.strip().strip('"') for p in re.split(r"[;\n]+", value or "")]
    paths = [Path(p) for p in parts if p]
    if not paths:
        fail(f"Choose the {label}.")
    for p in paths:
        if must_exist and not p.is_file():
            fail(f"File not found: {p}")
        if suffixes and p.suffix.lower() not in suffixes:
            fail(f"{p.name} is not a {'/'.join(s.lstrip('.').upper() for s in suffixes)} file.")
    return paths


def need_folder(value: str, label: str = "folder") -> Path:
    v = (value or "").strip().strip('"')
    if not v:
        fail(f"Choose a {label}.")
    p = Path(v)
    if not p.is_dir():
        fail(f"Folder not found: {p}")
    return p


def unique_path(path: Path) -> Path:
    """path, or 'name (2).ext', 'name (3).ext'... so nothing is ever overwritten."""
    if not path.exists():
        return path
    n = 2
    while True:
        cand = path.with_name(f"{path.stem} ({n}){path.suffix}")
        if not cand.exists():
            return cand
        n += 1


# Other spellings of the same file type: "photo.jpeg" is a JPG already, so it must not become "photo.jpeg.jpg".
SAME_TYPE = {".jpg": (".jpeg", ".jpe"), ".jpeg": (".jpg", ".jpe"), ".tif": (".tiff",), ".tiff": (".tif",),
             ".htm": (".html",), ".html": (".htm",)}


def output_file(value: str, default: Path, suffix: str, allowed: Iterable[str] = ()) -> Path:
    """Chosen save path or a default next to the input; never overwrites.

    `suffix` is added when the name has no extension the caller allows. Allowed are `suffix`, its other
    spellings (.jpeg for .jpg, .tiff for .tif, .htm for .html) and any extra `allowed` extensions."""
    v = (value or "").strip().strip('"')
    p = Path(v) if v else default
    ok = {suffix.lower(), *SAME_TYPE.get(suffix.lower(), ()), *(a.lower() for a in allowed)}
    if p.suffix.lower() not in ok:
        p = p.with_name(p.name + suffix)
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return unique_path(p)


def page_ranges(spec: str, total: int) -> list[int]:
    """'1-3, 5, 8-' -> zero-based page indexes, in the order given. 'all' or '' -> every page."""
    s = (spec or "").strip().lower()
    if s in ("", "all"):
        return list(range(total))
    out: list[int] = []
    for part in re.split(r"\s*,\s*", s):
        m = re.fullmatch(r"(\d+)?\s*-\s*(\d+)?|(\d+)", part)
        if not m or part == "-":
            fail(f'"{part}" is not a page or range. Use forms like 1-3, 5, 8-.')
        if m.group(3):
            a = b = int(m.group(3))
        else:
            a = int(m.group(1)) if m.group(1) else 1
            b = int(m.group(2)) if m.group(2) else total
        if a < 1 or b > total or a > b:
            fail(f'Pages "{part}" are outside 1 to {total}.')
        out.extend(range(a - 1, b))
    return out


# ---------- walking folders without leaving them ----------

# Windows reparse tags of folders/files that point somewhere else: junctions (and mounted drives) and symlinks.
IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003
IO_REPARSE_TAG_SYMLINK = 0xA000000C
LINK_REPARSE_TAGS = (IO_REPARSE_TAG_MOUNT_POINT, IO_REPARSE_TAG_SYMLINK)
_FILE_ATTRIBUTE_REPARSE_POINT = 0x400


@dataclass
class WalkStats:
    """What a walk left out: links/junctions not followed, folders the caller asked to skip, unreadable places."""
    links: int = 0
    skipped: int = 0
    unreadable: int = 0


def is_link_stat(st: os.stat_result) -> bool:
    """True for an lstat() result of a symlink or a Windows junction / mount point.

    Only those two reparse tags count: other reparse points (OneDrive placeholders, deduplicated files) are
    ordinary files and folders."""
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) in LINK_REPARSE_TAGS


def is_link(path: str | os.PathLike) -> bool:
    """True when path is a symlink or a Windows junction (or cannot be looked at, so is not followed)."""
    try:
        return is_link_stat(os.lstat(path))
    except OSError:
        return True


def _entry_is_link(entry: os.DirEntry) -> bool:
    if entry.is_symlink():
        return True
    is_junction = getattr(entry, "is_junction", None)  # Python 3.12+ only
    if is_junction is not None and is_junction():
        return True
    st = entry.stat(follow_symlinks=False)
    if is_link_stat(st):
        return True
    if getattr(st, "st_file_attributes", 0) & _FILE_ATTRIBUTE_REPARSE_POINT and not getattr(st, "st_reparse_tag", 0):
        return is_link(entry.path)  # cached data without the tag: ask again
    return False


def _name_test(names: Iterable) -> list:
    tests = []
    for n in names:
        if isinstance(n, re.Pattern):
            tests.append(n.fullmatch)
        elif str(n).strip():
            # "Resized" also covers "Resized (2)", "Resized (3)"... as unique_path names later runs
            tests.append(re.compile(re.escape(str(n).strip()) + r"(?: \(\d+\))?", re.IGNORECASE).fullmatch)
    return tests


def _key(path) -> str:
    return os.path.normcase(os.path.abspath(str(path).strip().strip('"')))


def walk_files(folder: str | os.PathLike, recursive: bool = True, skip: Iterable = (), skip_names: Iterable = (),
               stats: WalkStats | None = None) -> Iterator[Path]:
    """Files in a folder (and its subfolders when recursive), never following links or junctions.

    os.walk, os.scandir and Path.rglob walk into Windows junctions, so a scan can leave the chosen folder or go
    round in a loop. This walk skips every symlink and junction below `folder` (files and folders) and counts it
    in stats.links. Subfolders whose path is in `skip`, or whose name matches `skip_names` (a plain name also
    matches "name (2)"..., or give a compiled regex), are left out and counted in stats.skipped; use this for
    the app's own output folders from earlier runs. Folders and entries that cannot be read are counted in
    stats.unreadable. Files come folder by folder in name order; sort them if the order matters."""
    stats = stats if stats is not None else WalkStats()
    skip_keys = {_key(p) for p in skip if p and str(p).strip().strip('"')}
    name_tests = _name_test(skip_names)
    seen: set[tuple[int, int]] = set()
    stack = [os.fspath(folder)]
    while stack:
        d = stack.pop()
        try:
            st = os.stat(d)
            ident = (st.st_dev, st.st_ino)
            if st.st_ino:
                if ident in seen:  # the same folder reached twice (a bind mount): do not loop
                    stats.skipped += 1
                    continue
                seen.add(ident)
        except OSError:
            pass  # scandir below reports it
        try:
            with os.scandir(d) as it:
                entries = sorted(it, key=lambda e: (e.name.lower(), e.name))
        except OSError:
            stats.unreadable += 1
            continue
        subdirs = []
        for e in entries:
            try:
                if _entry_is_link(e):
                    if recursive or not e.is_dir():  # a linked folder only matters when walking into folders
                        stats.links += 1
                    continue
                if e.is_dir(follow_symlinks=False):
                    if not recursive:
                        continue
                    if any(t(e.name) for t in name_tests) or (skip_keys and _key(e.path) in skip_keys):
                        stats.skipped += 1
                    else:
                        subdirs.append(e.path)
                elif e.is_file(follow_symlinks=False):
                    yield Path(e.path)
            except OSError:
                stats.unreadable += 1
        stack.extend(reversed(subdirs))


# ---------- friendly messages when a file cannot be written ----------

_WIN_DISK_FULL = (39, 112)            # ERROR_HANDLE_DISK_FULL, ERROR_DISK_FULL
_WIN_TOO_LONG = (206,)                # ERROR_FILENAME_EXCED_RANGE
_WIN_NOT_FOUND = (2, 3, 161)          # file / path not found, bad path name (also what over-long paths give)


def is_write_error(e: BaseException) -> bool:
    """An OSError from the file system (has an errno or a Windows error code), not an encoder's own complaint."""
    return isinstance(e, OSError) and (e.errno is not None or getattr(e, "winerror", None) is not None)


def write_error_message(path: Path, e: OSError) -> str:
    """Plain words for why `path` could not be written (disk full, path too long, no permission...)."""
    win = getattr(e, "winerror", None)
    if e.errno == errno.ENOSPC or win in _WIN_DISK_FULL or getattr(errno, "EDQUOT", None) == e.errno:
        return f"Cannot write {path}: the disk is full. Free some space or choose another drive."
    if e.errno == errno.ENAMETOOLONG or win in _WIN_TOO_LONG:
        return f"Cannot write {path}: the path is too long. Choose a shorter name or a folder nearer the top of the drive."
    if isinstance(e, PermissionError) or e.errno in (errno.EACCES, errno.EPERM):
        return f"Cannot write {path}. Close it if it is open in another program, or choose another folder."
    if e.errno == errno.EROFS:
        return f"Cannot write {path}: the drive is read-only. Choose another folder."
    if e.errno == errno.ENOENT or win in _WIN_NOT_FOUND:
        return (f"Cannot write {path}: the folder was not found (it may have been removed, or the path may be "
                "too long). Choose another folder.")
    return f"Cannot write {path} ({e.strerror or e}). Choose another folder."


def move_no_replace(tmp: Path, out: Path) -> None:
    """Move the finished temporary file `tmp` to `out`, never replacing a file that is at `out` by then
    (FileExistsError, and `tmp` is left for the caller to remove).

    A hard link is made first: it fails at once if `out` exists, with no moment when another program's file
    could be replaced. Where links are not possible (FAT32/exFAT USB drives, some network shares) the file is
    renamed instead; on Windows a rename never replaces a file either."""
    tmp, out = Path(tmp), Path(out)
    try:
        os.link(tmp, out)
    except FileExistsError:
        raise
    except (OSError, NotImplementedError):  # no hard links on this drive
        if os.name != "nt" and os.path.lexists(out):  # elsewhere rename would replace: check first
            raise FileExistsError(errno.EEXIST, "File exists", str(out))
        os.rename(tmp, out)
        return
    remove_partial(tmp)  # the finished file is at `out` now; a leftover .part (still locked) is harmless


def remove_partial(tmp: Path) -> None:
    """Delete a half-written temporary file, ignoring a failure (it may still be locked on Windows).

    A read-only temporary file (shutil.copy2 copies the source's read-only attribute) cannot be deleted on
    Windows, so on a PermissionError the read-only bit is cleared and the delete is tried once more."""
    p = Path(tmp)
    try:
        p.unlink(missing_ok=True)
        return
    except PermissionError:
        pass
    except OSError:
        return
    try:
        os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
        p.unlink(missing_ok=True)
    except OSError:
        pass


_PLAIN_NUMBER = re.compile(r"[+-]?(\d{1,3}(,\d{2,3})*|\d+)(\.\d+)?%?")


def csv_safe_cell(value) -> str:
    """A table cell made safe to open in Excel: text that starts like a formula (= + - @, tab or
    return) gets a leading apostrophe, so it shows as typed and never runs. Plain numbers such as
    "-1,250.50" or "+5%" are left alone, so they still add up."""
    s = "" if value is None else str(value)
    if not s or s[0] not in "=+-@\t\r":
        return s
    return s if _PLAIN_NUMBER.fullmatch(s) else "'" + s
