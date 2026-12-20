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

from smallapps_win.files import is_link_stat, move_no_replace, remove_partial, unique_path
from smallapps_win.spec import fail

TIME_SLACK = 2.0  # FAT/exFAT USB drives keep modified times to the nearest 2 seconds
CHUNK = 1 << 20
REMOVED = "_removed by mirror"
EXTRAS = ["Keep them", "Move them to a '_removed by mirror' folder", "Delete them permanently"]
COMPARE = ["Size and date (fast)", "Content (reads every file)"]
NEW, CHANGED, EXTRA, NEWDIR, EXTRADIR, CONFLICT = "Copy new", "Update", "Extra in backup", "Create folder", \
    "Extra folder", "Conflict"


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    """A symlink or a Windows junction / mount point: never followed, copied, replaced or removed."""
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return is_link_stat(st)


def long_path(p) -> str:
    """On Windows, the \\\\?\\ form of paths of 250 characters or more, so deep folders still copy."""
    s = os.path.abspath(p)
    if os.name != "nt" or len(s) < 250 or s.startswith("\\\\?\\"):
        return s
    return "\\\\?\\UNC\\" + s[2:] if s.startswith("\\\\") else "\\\\?\\" + s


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


def scan(root: Path, skip: list[str], ignore_top: str | None = None) -> dict:
    """What is in a folder tree, keyed by the lower-case relative path:
    files {key: (rel, size, mtime)}, dirs {key: rel}, bad {keys that could not be read},
    links {key: rel} (symlinks and junctions: never followed) and clash {key: [rels]} (names that differ only
    in upper/lower case, possible on case-sensitive folders: Windows would mix them up, so they are left alone).
    Skipped names and the backup's own '_removed by mirror' folder are left out."""
    files, dirs, bad, links, clash = {}, {}, set(), {}, {}
    stack = [str(root)]
    while stack:
        here = stack.pop()
        try:
            with os.scandir(here) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError:
            bad.add(_key(os.path.relpath(here, root)) if here != str(root) else "")
            continue
        for e in entries:
            if any(fnmatch.fnmatchcase(e.name.lower(), p) for p in skip):
                continue
            if ignore_top and here == str(root) and e.name.casefold() == ignore_top.casefold():
                continue
            rel = os.path.relpath(e.path, root)
            k = _key(rel)
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                bad.add(k)
                continue
            if k in files or k in dirs or k in links:
                first = files[k][0] if k in files else dirs.get(k) or links[k]
                clash.setdefault(k, [first]).append(rel)
                continue
            if is_link(e.path, st):
                links[k] = rel
            elif stat.S_ISDIR(st.st_mode):
                dirs[k] = rel
                stack.append(e.path)
            elif stat.S_ISREG(st.st_mode):
                files[k] = (rel, st.st_size, st.st_mtime)
    for k in clash:  # neither spelling is copied or removed
        files.pop(k, None)
        dirs.pop(k, None)
        links.pop(k, None)
        bad.add(k)
    return {"files": files, "dirs": dirs, "bad": bad, "links": links, "clash": clash}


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
    S = scan(source, skip, REMOVED)
    B = scan(backup, skip, REMOVED) if backup.is_dir() else scan_empty()
    sf, sd, bad_s = S["files"], S["dirs"], S["bad"]
    bf, bd, bad_b = B["files"], B["dirs"], B["bad"]
    # Each operation: (kind, path in the backup, detail, size, path in the source)
    ops, same, unreadable = [], 0, 0

    def blocked(k: str) -> str:
        """Why nothing can be put at k in the backup: a parent is a file there, or k or a parent is a link or
        junction there (writing through it would land outside the backup). '' when nothing is in the way."""
        parts = k.split("/")
        for i in range(1, len(parts) + 1):
            head = "/".join(parts[:i])
            if head in B["links"]:
                return "a link or junction in the backup is in the way: left alone"
            if i < len(parts) and head in bf:
                return "a file in the backup is in the way: left alone"
        return ""

    for k, (rel, size, mtime) in sorted(sf.items()):
        why = blocked(k) or ("a folder in the backup is in the way: left alone" if k in bd else "")
        if why:
            ops.append((CONFLICT, rel, why, size, rel))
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
                if same_content(Path(long_path(source / rel)), Path(long_path(backup / brel))):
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
        why = blocked(k) or ("a file in the backup has this folder's name: left alone" if k in bf else "")
        if why:
            ops.append((CONFLICT, rel, why, None, rel))
        elif k not in bd:
            ops.append((NEWDIR, rel, "", None, rel))
    for k, rels in sorted(S["clash"].items()):
        ops.append((CONFLICT, " | ".join(rels), "names differ only in upper/lower case: left alone", None, rels[0]))
    # A backup file whose source folder (or the file itself) could not be read is never treated as extra.
    for k, (rel, size, _) in sorted(bf.items()):
        if k not in sf and k not in sd and not under(k, bad_s):
            ops.append((EXTRA, rel, "not in the source", size, rel))
    for k, rel in sorted(bd.items()):
        if k not in sd and k not in sf and not under(k, bad_s):
            ops.append((EXTRADIR, rel, "not in the source", None, rel))
    return {"ops": ops, "same": same, "errors": len(bad_s) + len(bad_b) + unreadable, "source_files": len(sf),
            "backup_files": len(bf), "links": len(S["links"]) + len(B["links"])}


def scan_empty() -> dict:
    return {"files": {}, "dirs": {}, "bad": set(), "links": {}, "clash": {}}


def _copy(src: Path, dest: Path, replace: bool) -> None:
    """Copy through a temporary '.mirror-part' file. A new file never replaces one that appeared meanwhile."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = unique_path(dest.with_name(dest.name + ".mirror-part"))
    try:
        shutil.copy2(long_path(src), long_path(tmp))
        mode = os.stat(long_path(tmp)).st_mode
        read_only = not mode & stat.S_IWUSR
        if read_only:  # a read-only part file could not be tidied away on Windows
            os.chmod(long_path(tmp), mode | stat.S_IWUSR)
        if replace:
            os.replace(long_path(tmp), long_path(dest))
        else:
            move_no_replace(Path(long_path(tmp)), Path(long_path(dest)))
        if read_only:
            os.chmod(long_path(dest), mode)
    except OSError:
        remove_partial(Path(long_path(tmp)))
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
                try:
                    _copy(source / rel, backup / rel, replace=False)
                    status[i] = "copied"
                except FileExistsError:
                    status[i] = "skipped: a file with this name appeared in the backup meanwhile"
            elif kind == CHANGED:  # the backup keeps its own spelling of the name
                _copy(source / src_rel, backup / rel, replace=True)
                status[i] = "updated"
            elif kind == EXTRA:
                if extras == EXTRAS[0]:
                    status[i] = "kept"
                elif extras == EXTRAS[1]:
                    dest = unique_path(bin_dir / rel)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    os.rename(long_path(backup / rel), long_path(dest))  # same drive: a quick, safe move
                    status[i] = "moved to " + REMOVED
                else:
                    os.unlink(long_path(backup / rel))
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

