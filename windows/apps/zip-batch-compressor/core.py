"""Zip Batch Compressor core: make one .zip for every sub-folder of a folder.

Each zip is written under a temporary name and renamed when complete, so a failed or cancelled run never
leaves a half-written zip with a real name. Existing zips are never overwritten. Originals are never deleted."""
from __future__ import annotations

import os
import stat
import zipfile
from pathlib import Path

from smallapps_win.spec import fail

LEVELS = {"Normal": (zipfile.ZIP_DEFLATED, 6), "Maximum (slower)": (zipfile.ZIP_DEFLATED, 9),
          "Store only (no compression, fastest)": (zipfile.ZIP_STORED, None)}
EXISTING = ["Skip that folder", "Make 'name (2).zip'"]
SKIP_NAMES = {"thumbs.db", "desktop.ini", ".ds_store"}



def is_link(path) -> bool:
    """A symlink or a Windows junction. These are never followed, so a scan cannot leave the chosen
    folder or loop (os.walk only skips symlinks; it walks into junctions)."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT

def subfolders(parent: Path, out_dir: Path) -> list[Path]:
    if not parent.is_dir():
        fail(f"Folder not found: {parent}")
    out_key = os.path.normcase(str(out_dir.resolve()))
    try:
        subs = [p for p in parent.iterdir() if p.is_dir() and not is_link(p)
                and os.path.normcase(str(p.resolve())) != out_key]
    except OSError as e:
        fail(f"Cannot read {parent} ({e.strerror or e}).")
    return sorted(subs, key=lambda p: p.name.lower())


def contents(folder: Path, junk: bool) -> tuple[list[Path], list[Path], int]:
    """(files, empty folders, bytes) under folder; links are not followed."""
    files, empties, total = [], [], 0
    for dirpath, dirs, names in os.walk(folder):
        here = Path(dirpath)
        dirs[:] = sorted(d for d in dirs if not is_link(here / d))
        kept = sorted(n for n in names if not (junk and n.lower() in SKIP_NAMES) and not (here / n).is_symlink())
        if not dirs and not kept and here != folder:
            empties.append(here)
        for n in kept:
            p = here / n
            try:
                total += p.stat().st_size
            except OSError:
                pass
            files.append(p)
    return files, empties, total


def target_for(folder: Path, out_dir: Path, existing: str) -> Path | None:
    t = out_dir / f"{folder.name}.zip"
    if not t.exists():
        return t
    if existing == EXISTING[0]:
        return None
    i = 2
    while (out_dir / f"{folder.name} ({i}).zip").exists():
        i += 1
    return out_dir / f"{folder.name} ({i}).zip"


def make_zip(folder: Path, target: Path, level: str, top_folder: bool, junk: bool = True) -> dict:
    """Zip one folder. Returns files, bytes, zip size and unreadable file names."""
    method, lvl = LEVELS[level]
    files, empties, total = contents(folder, junk)
    prefix = folder.name + "/" if top_folder else ""
    tmp, i = target.with_name(target.name + ".partial"), 2
    while tmp.exists():  # never touch a file this run did not create
        tmp, i = target.with_name(f"{target.name}.{i}.partial"), i + 1
    unreadable = []
    try:
        with zipfile.ZipFile(tmp, "x", method, compresslevel=lvl, allowZip64=True, strict_timestamps=False) as z:
            if top_folder:
                z.writestr(prefix, b"")   # a str name ending in / is stored as a folder entry
            for d in empties:
                z.writestr(prefix + d.relative_to(folder).as_posix() + "/", b"")
            for p in files:
                arc = prefix + p.relative_to(folder).as_posix()
                try:
                    z.write(p, arc)
                except OSError:
                    unreadable.append(str(p.relative_to(folder)))
        if target.exists():
            fail(f"{target.name} appeared while zipping; nothing was replaced.")
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return {"files": len(files) - len(unreadable), "bytes": total, "zip": target.stat().st_size,
            "unreadable": unreadable}
