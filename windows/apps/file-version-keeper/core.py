"""File Version Keeper core: keep dated copies ("versions") of one file and bring an old one back.

Each saved version is a copy named after the file and the moment it was saved, e.g.
"Budget 2026-12-17 14-05-09.xlsx" (Windows does not allow ':' in names, so the time uses '-'), in a versions
folder (by default "<file name> versions" next to the file). A version is only saved when the file differs
from the newest version (SHA-256 of the contents), so pressing Save twice keeps one copy. Old versions are
deleted only when the user ticks that option, and only files this app named. Restoring writes a separate
"(restored ...)" copy unless the user chooses to put the version back in place of the file; then the
current file is saved as a version first, so nothing is lost.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from smallapps_win.files import is_write_error, move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.spec import fail, number

SAVE, LIST, RESTORE = "Save a version now", "List the versions", "Restore a version"
ACTIONS = [SAVE, LIST, RESTORE]
FMT = "%Y-%m-%d %H-%M-%S"
MAX_KEEP = 10_000


@dataclass
class Version:
    path: Path
    saved: datetime
    size: int


def need_file(value) -> Path:
    v = str(value or "").strip().strip('"')
    if not v:
        fail("Choose the file to keep versions of.")
    p = Path(v)
    if not p.is_file():
        fail(f"File not found: {p}")
    return p


def versions_dir(file: Path, value) -> Path:
    v = str(value or "").strip().strip('"')
    d = Path(v) if v else file.parent / f"{file.name} versions"
    if d.exists() and not d.is_dir():
        fail(f"{d} is a file, not a folder.")
    if os.path.normcase(os.path.abspath(d)) == os.path.normcase(os.path.abspath(file.parent)):
        fail("Choose a separate folder for the versions, not the folder the file is in.")
    return d


def keep_count(value) -> int:
    return int(number(str(value).strip() or "0", "Versions to keep", integer=True, minimum=0, maximum=MAX_KEEP))


def _pattern(file: Path) -> re.Pattern:
    return re.compile(re.escape(file.stem) + r" (\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2})(?: \((\d+)\))?"
                      + re.escape(file.suffix), re.IGNORECASE)


def list_versions(file: Path, vdir: Path) -> list[Version]:
    """Versions of this file in vdir, newest first (only names this app makes)."""
    if not vdir.is_dir():
        return []
    pat = _pattern(file)
    found = []
    for e in os.scandir(vdir):
        m = pat.fullmatch(e.name)
        if not m or not e.is_file(follow_symlinks=False):
            continue
        try:
            when = datetime.strptime(m.group(1), FMT)
        except ValueError:
            continue
        found.append((when, int(m.group(2) or 1), Version(Path(e.path), when, e.stat().st_size)))
    found.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [v for _, _, v in found]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
    except OSError as e:
        fail(f"Cannot read {path.name} ({e.strerror or e}). Close it if another program has it open.")
    return h.hexdigest()


def _copy_new(src: Path, dest: Path) -> Path:
    """Copy src to dest (or 'dest (2)'...), through a .part file; never replaces anything."""
    dest = unique_path(dest)
    tmp = dest.with_name(dest.name + ".part")
    try:
        shutil.copy2(src, tmp)
        move_no_replace(tmp, dest)
    except FileExistsError:
        remove_partial(tmp)
        return _copy_new(src, dest)
    except OSError as e:
        remove_partial(tmp)
        if is_write_error(e):
            fail(write_error_message(dest, e))
        raise
    return dest


def save(file: Path, vdir: Path, now: datetime) -> tuple[Path | None, str]:
    """(new version or None, what happened)."""
    versions = list_versions(file, vdir)
    current = sha256(file)
    if versions and sha256(versions[0].path) == current:
        return None, f"The file has not changed since the newest version ({versions[0].path.name}); no copy made."
    try:
        vdir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        fail(write_error_message(vdir, e))
    dest = _copy_new(file, vdir / f"{file.stem} {now.strftime(FMT)}{file.suffix}")
    return dest, f"Saved {dest.name}."


def prune(versions: list[Version], keep: int) -> tuple[list[Path], list[Path]]:
    """Delete versions beyond the newest `keep` (keep 0 = delete none). Returns (deleted, could not delete)."""
    gone, bad = [], []
    if keep <= 0:
        return gone, bad
    for v in versions[keep:]:
        try:
            v.path.unlink()
            gone.append(v.path)
        except OSError:
            bad.append(v.path)
    return gone, bad


def pick(versions: list[Version], which) -> Version:
    """'1' = newest, '2' = the one before... or a version's file name."""
    w = str(which or "").strip().strip('"')
    if not versions:
        fail("There are no versions of this file yet.")
    if not w:
        fail("Enter which version to restore: its number in the list (1 = newest).")
    for v in versions:
        if v.path.name.lower() == w.lower():
            return v
    n = int(number(w, "Version to restore", integer=True, minimum=1))
    if n > len(versions):
        fail(f"There are only {len(versions)} versions. Enter a number from 1 to {len(versions)}.")
    return versions[n - 1]


def restore(file: Path, vdir: Path, which, now: datetime, in_place: bool) -> tuple[Path, str]:
    versions = list_versions(file, vdir)
    v = pick(versions, which)
    if not in_place:
        dest = _copy_new(v.path, file.with_name(f"{file.stem} (restored {v.saved.strftime(FMT)}){file.suffix}"))
        return dest, f"Wrote {dest.name} next to the file; the file itself was not changed."
    saved, _ = save(file, vdir, now)  # the current contents are kept as a version first
    tmp = unique_path(file.with_name(file.name + ".restoring"))
    try:
        shutil.copy2(v.path, tmp)
        os.replace(tmp, file)  # the user asked to put it back; the old contents are already a version
    except OSError as e:
        remove_partial(tmp)
        fail(f"Cannot put the version back ({e.strerror or e}). Close the file if it is open and try again.")
    first = (f"The current file was first saved as {saved.name}. " if saved else
             f"The current file is already kept as {versions[0].path.name}. ")
    return file, first + f"{file.name} now has the contents of {v.path.name}."
