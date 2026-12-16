"""Folder Compare core: match files by relative path and report what differs."""
from __future__ import annotations

import os
import stat as stat_mod
from pathlib import Path

from smallapps_win.spec import fail

CHUNK = 1 << 20
TIME_SLACK = 2.0  # FAT/exFAT drives store modified times to the nearest 2 seconds

SAME, DIFFERENT, ONLY_A, ONLY_B = "Same", "Different", "Only in A", "Only in B"
FOLDER_ONLY_A, FOLDER_ONLY_B = "Folder only in A", "Folder only in B"
UNREADABLE = "Unreadable"


def _key(rel: str) -> str:
    """Windows matches names without regard to case, so 'Photo.JPG' and 'photo.jpg' are the same file."""
    return rel.replace("\\", "/").casefold()


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    """A symlink or a Windows junction, from the reparse tag (DirEntry.is_junction() only exists from Python 3.12)."""
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)
    except OSError:
        return True
    return stat_mod.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT


def scan(root: Path, recursive: bool = True) -> tuple[dict[str, tuple[str, int, float]], dict[str, str], int]:
    """({key: (relative path, size, mtime)} of regular files, {key: relative path} of sub-folders, unreadable count).

    Links and junctions are listed neither as files nor followed, so a loop cannot hang the scan."""
    files: dict[str, tuple[str, int, float]] = {}
    dirs: dict[str, str] = {}
    errors = 0
    stack = [root]
    while stack:
        here = stack.pop()
        try:
            entries = list(os.scandir(here))
        except OSError:
            errors += 1
            continue
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                errors += 1
                continue
            rel = os.path.relpath(e.path, root).replace("\\", "/")
            if is_link(e.path, st):
                continue
            if stat_mod.S_ISDIR(st.st_mode):
                dirs.setdefault(_key(rel), rel)
                if recursive:
                    stack.append(Path(e.path))
            elif stat_mod.S_ISREG(st.st_mode):
                files.setdefault(_key(rel), (rel, st.st_size, st.st_mtime))
    return files, dirs, errors


def same_content(a: Path, b: Path) -> bool:
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            x, y = fa.read(CHUNK), fb.read(CHUNK)
            if x != y:
                return False
            if not x:
                return True


def _inside(child: Path, parent: Path) -> bool:
    c, p = os.path.normcase(str(child.resolve())), os.path.normcase(str(parent.resolve()))
    return c == p or c.startswith(p.rstrip(os.sep) + os.sep)


def compare(a: Path, b: Path, by_content: bool = False, recursive: bool = True) -> dict:
    """Compare folder A with folder B.

    Returns {"rows": [(status, relative path, detail, size A, size B, mtime A, mtime B)], "counts": {...},
    "errors": n}. A folder that exists on one side only is reported once, with the number of files in it,
    instead of listing every file inside it."""
    for p, name in ((a, "A"), (b, "B")):
        if not p.is_dir():
            fail(f"Folder {name} not found: {p}")
    if _inside(a, b) or _inside(b, a):
        if os.path.normcase(str(a.resolve())) == os.path.normcase(str(b.resolve())):
            fail("Folder A and folder B are the same folder. Choose two different folders.")
        if recursive:
            fail("One folder is inside the other. Choose two separate folders, or untick 'Include subfolders'.")
    fa, da, err_a = scan(a, recursive)
    fb, db, err_b = scan(b, recursive)

    def top_only(key: str, other: dict) -> bool:
        """True if this folder is missing on the other side but its parent is not."""
        parent = key.rsplit("/", 1)[0] if "/" in key else ""
        return key not in other and (parent == "" or parent in other)

    tops_a = {k for k in da if top_only(k, db)}
    tops_b = {k for k in db if top_only(k, da)}

    def top_of(key: str, tops: set[str]) -> str | None:
        """The one-sided folder this file lives in, if any (checks each parent folder of the path)."""
        parts = key.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            t = "/".join(parts[:i])
            if t in tops:
                return t
        return None

    rows: list[tuple] = []
    counts = {SAME: 0, DIFFERENT: 0, ONLY_A: 0, ONLY_B: 0, FOLDER_ONLY_A: 0, FOLDER_ONLY_B: 0, UNREADABLE: 0}
    inside: dict[tuple[str, str], list[int]] = {}
    for k in sorted(set(fa) | set(fb)):
        ra, rb = fa.get(k), fb.get(k)
        if ra and not rb:
            t = top_of(k, tops_a)
            if t is not None:
                inside.setdefault(("A", t), []).append(ra[1])
                continue
            rows.append((ONLY_A, ra[0], "", ra[1], None, ra[2], None))
            counts[ONLY_A] += 1
        elif rb and not ra:
            t = top_of(k, tops_b)
            if t is not None:
                inside.setdefault(("B", t), []).append(rb[1])
                continue
            rows.append((ONLY_B, rb[0], "", None, rb[1], None, rb[2]))
            counts[ONLY_B] += 1
        else:
            status, detail = _compare_pair(a / ra[0], b / rb[0], ra, rb, by_content)
            rows.append((status, ra[0], detail, ra[1], rb[1], ra[2], rb[2]))
            counts[status] += 1
    for side, status, tops, dirs in (("A", FOLDER_ONLY_A, tops_a, da), ("B", FOLDER_ONLY_B, tops_b, db)):
        for t in tops:
            sizes = inside.get((side, t), [])
            detail = f"{len(sizes)} file(s) inside" if recursive else "contents not compared (subfolders off)"
            total = sum(sizes) if recursive else None
            rows.append((status, dirs[t] + "/", detail, total if side == "A" else None,
                         total if side == "B" else None, None, None))
            counts[status] += 1
    order = {UNREADABLE: 0, DIFFERENT: 0, ONLY_A: 1, FOLDER_ONLY_A: 1, ONLY_B: 2, FOLDER_ONLY_B: 2, SAME: 3}
    rows.sort(key=lambda r: (order.get(r[0], 0), r[1].casefold()))
    return {"rows": rows, "counts": counts, "errors": err_a + err_b}


def _compare_pair(pa: Path, pb: Path, ra, rb, by_content: bool) -> tuple[str, str]:
    size_a, size_b, ta, tb = ra[1], rb[1], ra[2], rb[2]
    newer = "" if abs(ta - tb) <= TIME_SLACK else ("A is newer" if ta > tb else "B is newer")
    if size_a != size_b:
        return DIFFERENT, "size differs" + (f", {newer}" if newer else "")
    if by_content:
        try:
            if same_content(pa, pb):
                return SAME, "same content" + (f" (dates differ, {newer})" if newer else "")
        except OSError:
            return UNREADABLE, "could not read one of the files"
        return DIFFERENT, "content differs" + (f", {newer}" if newer else "")
    if newer:
        return DIFFERENT, f"same size, {newer}"
    return SAME, "same size and date"
