"""Folder Sync (Mirror) core: make a backup folder an exact copy of a source folder, one way.

New and changed files are copied from the source (each through a temporary file, so a cut-off copy never
replaces a good backup). Files that exist only in the backup are kept, moved to a dated '_removed by mirror'
folder inside the backup, or deleted, as the user chooses. Nothing in the source is ever changed."""
from __future__ import annotations

import fnmatch
import os
import re
import shutil
import stat
from datetime import datetime
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.spec import fail

MOUNT_POINT = 0xA0000003
TIME_SLACK = 2.0  # FAT/exFAT USB drives keep modified times to the nearest 2 seconds
CHUNK = 1 << 20
REMOVED = "_removed by mirror"
EXTRAS = ["Keep them", "Move them to a '_removed by mirror' folder", "Delete them permanently"]
COMPARE = ["Size and date (fast)", "Content (reads every file)"]
NEW, CHANGED, EXTRA, NEWDIR, EXTRADIR, CONFLICT = "Copy new", "Update", "Extra in backup", "Create folder", \
    "Extra folder", "Conflict"


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == MOUNT_POINT


def _key(rel: str) -> str:
    return rel.replace("\\", "/").casefold()


def _norm(p) -> str:
    return os.path.normcase(os.path.abspath(p))


def inside(child: Path, parent: Path) -> bool:
    c, p = _norm(child), _norm(parent)
    return c == p or c.startswith(p.rstrip(os.sep) + os.sep)


def parse_patterns(text: str) -> list[str]:
    pats = [p.strip().strip('"').lower() for p in re.split(r"[;,]+", text or "") if p.strip()]
    for p in pats:
        if "/" in p or "\\" in p:
            fail(f'"{p}" contains a folder. Use name patterns such as *.tmp or Thumbs.db.')
    return pats


def scan(root: Path, skip: list[str], ignore_top: str | None = None) -> tuple[dict, dict, set]:
    """({key: (rel, size, mtime)} files, {key: rel} folders, {keys that could not be read}). Links, junctions,
    skipped names and the backup's own '_removed by mirror' folder are left out."""
    files, dirs, bad = {}, {}, set()
    stack = [str(root)]
    while stack:
        here = stack.pop()
        try:
            with os.scandir(here) as it:
                entries = list(it)
        except OSError:
            bad.add(_key(os.path.relpath(here, root)) if here != str(root) else "")
            continue
        for e in entries:
            if any(fnmatch.fnmatchcase(e.name.lower(), p) for p in skip):
                continue
            rel = os.path.relpath(e.path, root)
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                bad.add(_key(rel))
                continue
            if stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode):
                if is_link(e.path, st) or (ignore_top and here == str(root) and e.name.casefold() == ignore_top.casefold()):
                    continue
                dirs[_key(rel)] = rel
                stack.append(e.path)
            elif stat.S_ISREG(st.st_mode):
                files[_key(rel)] = (rel, st.st_size, st.st_mtime)
    return files, dirs, bad


def under(k: str, bad: set) -> bool:
    """True if k is, or is inside, an item that could not be read ('' = the whole folder)."""
    return any(b == "" or k == b or k.startswith(b + "/") for b in bad)


def same_content(a: Path, b: Path) -> bool:
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            x, y = fa.read(CHUNK), fb.read(CHUNK)
            if x != y:
                return False
            if not x:
                return True


def plan(source: Path, backup: Path, skip: list[str], by_content: bool) -> dict:
    sf, sd, bad_s = scan(source, skip)
    bf, bd, bad_b = scan(backup, skip, REMOVED) if backup.is_dir() else ({}, {}, set())
    # Each operation: (kind, path in the backup, detail, size, path in the source)
    ops, same, unreadable = [], 0, 0

    def blocked(k: str) -> bool:
        """A parent folder of this path is a file in the backup, so nothing can be put under it."""
        parts = k.split("/")
        return any("/".join(parts[:i]) in bf for i in range(1, len(parts)))

    for k, (rel, size, mtime) in sorted(sf.items()):
        if k in bd or blocked(k):
            ops.append((CONFLICT, rel, "a folder or file in the backup is in the way: left alone", size, rel))
            continue
        old = bf.get(k)
        if not old:
            ops.append((NEW, rel, "", size, rel))
            continue
        brel, bsize, bmtime = old
        if bsize != size:
            ops.append((CHANGED, brel, f"size {bsize:,} -> {size:,} bytes", size, rel))
        elif by_content:
            try:
                if same_content(source / rel, backup / brel):
                    same += 1
                else:
                    ops.append((CHANGED, brel, "content differs", size, rel))
            except OSError:
                unreadable += 1
        elif abs(mtime - bmtime) > TIME_SLACK:
            ops.append((CHANGED, brel, "date differs" + (" (the backup copy is newer)" if bmtime > mtime else ""),
                        size, rel))
        else:
            same += 1
    for k, rel in sorted(sd.items()):
        if k in bf or blocked(k):
            ops.append((CONFLICT, rel, "a file in the backup has this folder's name: left alone", None, rel))
        elif k not in bd:
            ops.append((NEWDIR, rel, "", None, rel))
    # A backup file whose source folder (or the file itself) could not be read is never treated as extra.
    for k, (rel, size, _) in sorted(bf.items()):
        if k not in sf and k not in sd and not under(k, bad_s):
            ops.append((EXTRA, rel, "not in the source", size, rel))
    for k, rel in sorted(bd.items()):
        if k not in sd and k not in sf and not under(k, bad_s):
            ops.append((EXTRADIR, rel, "not in the source", None, rel))
    return {"ops": ops, "same": same, "errors": len(bad_s) + len(bad_b) + unreadable, "source_files": len(sf),
            "backup_files": len(bf)}


def _copy(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = unique_path(dest.with_name(dest.name + ".mirror-part"))
    try:
        shutil.copy2(src, tmp)
        os.replace(tmp, dest)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def run(source: Path, backup: Path, ops: list, extras: str, now: datetime) -> list[str]:
    """Carry out the plan. Returns one status per operation, in the same order."""
    status = ["" for _ in ops]
    bin_dir = backup / REMOVED / now.strftime("%Y-%m-%d %H%M%S")
    order = sorted(range(len(ops)), key=lambda i: ({NEWDIR: 0, NEW: 1, CHANGED: 1, EXTRA: 2, EXTRADIR: 3,
                                                    CONFLICT: 4}[ops[i][0]], -ops[i][1].count(os.sep)
                                                   if ops[i][0] == EXTRADIR else 0))
    for i in order:
        kind, rel, _, _, src_rel = ops[i]
        try:
            if kind == NEWDIR:
                (backup / rel).mkdir(parents=True, exist_ok=True)
                status[i] = "created"
            elif kind == NEW:
                _copy(source / rel, backup / rel)
                status[i] = "copied"
            elif kind == CHANGED:  # the backup keeps its own spelling of the name
                _copy(source / src_rel, backup / rel)
                status[i] = "updated"
            elif kind == EXTRA:
                if extras == EXTRAS[0]:
                    status[i] = "kept"
                elif extras == EXTRAS[1]:
                    dest = unique_path(bin_dir / rel)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(backup / rel), str(dest))
                    status[i] = "moved to " + REMOVED
                else:
                    (backup / rel).unlink()
                    status[i] = "deleted"
            elif kind == EXTRADIR:
                if extras == EXTRAS[0]:
                    status[i] = "kept"
                else:
                    try:
                        (backup / rel).rmdir()  # only once empty: its files were handled above
                        status[i] = "removed (empty)"
                    except OSError:
                        status[i] = "kept: still holds skipped files"
            else:
                status[i] = "skipped"
        except OSError as e:
            status[i] = f"failed: {e.strerror or e}"
    return status

