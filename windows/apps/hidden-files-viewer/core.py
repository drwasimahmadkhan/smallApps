"""Hidden Files Viewer core: list items that carry the Windows hidden or system flag.

On Windows the flags come from the file system (what `attrib` shows). On other systems a name that starts
with a dot counts as hidden and nothing is a system file, so the app still runs there for testing.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path

from smallapps_win.spec import fail

READONLY, HIDDEN, SYSTEM, ARCHIVE = 0x1, 0x2, 0x4, 0x20
MOUNT_POINT = 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT: a junction
MAX_ROWS = 20000
SHOW = ["Hidden or system", "Hidden only", "System only"]

KNOWN = {
    "desktop.ini": "Folder view settings made by Windows (harmless)",
    "thumbs.db": "Picture thumbnail cache made by Windows (safe to delete)",
    "ehthumbs.db": "Media thumbnail cache made by Windows (safe to delete)",
    "$recycle.bin": "Recycle Bin of this drive",
    "recycler": "Recycle Bin of an old Windows XP drive",
    "system volume information": "Restore points and search index (leave alone)",
    "pagefile.sys": "Windows memory file (leave alone)",
    "hiberfil.sys": "Windows hibernation file (leave alone)",
    "swapfile.sys": "Windows memory file (leave alone)",
    "autorun.inf": "Runs when the drive is opened; on a USB drive this is often a virus",
    ".ds_store": "Folder settings left by a Mac (safe to delete)",
    "$windows.~bt": "Left over from a Windows upgrade",
    "$windows.~ws": "Left over from a Windows upgrade",
}
SHORTCUT_VIRUS = ("Hidden folder with a shortcut of the same name next to it: a sign of the USB "
                  "'shortcut virus'. Scan the drive, delete the shortcut, then unhide the folder.")


def attrs_of(path: str, st: os.stat_result) -> int:
    """Windows attribute bits of an item (READONLY, HIDDEN, SYSTEM, ARCHIVE ...)."""
    a = getattr(st, "st_file_attributes", None)
    if a is not None:
        return a
    out = HIDDEN if os.path.basename(path).startswith(".") else 0
    if not st.st_mode & stat.S_IWUSR:
        out |= READONLY
    return out


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    """A symlink or a Windows junction (never followed: os.walk and scandir walk into junctions)."""
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == MOUNT_POINT


def flag_text(a: int) -> str:
    return " ".join(t for bit, t in ((HIDDEN, "Hidden"), (SYSTEM, "System"), (READONLY, "Read-only")) if a & bit)


def explain(name: str, kind: str, siblings: set[str]) -> str:
    low = name.lower()
    if low in KNOWN:
        return KNOWN[low]
    if low.startswith("~$"):
        return "Temporary file of an open or crashed Office document"
    if low.startswith("._"):
        return "Extra data left by a Mac (safe to delete)"
    if kind == "Folder" and low + ".lnk" in siblings:
        return SHORTCUT_VIRUS
    if low.endswith((".exe", ".vbs", ".js", ".bat", ".cmd", ".scr")):
        return "Hidden program or script: check it with your antivirus"
    return ""


def scan(folder: Path, show: str = SHOW[0], recursive: bool = True) -> dict:
    """Rows [relative path, kind, flags, bytes, files inside, mtime, note] of hidden/system items and totals.

    A listed folder's size counts everything inside it. Links and junctions are listed but never followed."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    if show not in SHOW:
        fail("Choose which items to show.")
    want = HIDDEN | SYSTEM if show == SHOW[0] else HIDDEN if show == SHOW[1] else SYSTEM
    rows: list[list] = []
    errors = 0
    hidden_bytes = 0
    truncated = False
    # (folder, list items here?, indexes of listed folders this one is inside, inside a hidden folder?)
    stack: list[tuple[str, bool, tuple[int, ...], bool]] = [(str(folder), True, (), False)]
    while stack:
        here, listing, owners, under_hidden = stack.pop()
        try:
            with os.scandir(here) as it:
                entries = sorted(it, key=lambda e: e.name.lower())
        except OSError:
            errors += 1
            continue
        names = {e.name.lower() for e in entries}
        subdirs = []
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                errors += 1
                continue
            a = attrs_of(e.path, st)
            link = is_link(e.path, st) if stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode) else False
            kind = "Link" if link else "Folder" if stat.S_ISDIR(st.st_mode) else "File"
            size = st.st_size if kind == "File" else 0
            hidden_here = bool(a & HIDDEN)
            if kind == "File" and (hidden_here or under_hidden):
                hidden_bytes += size
            row_owners = owners
            if listing and a & want:
                if len(rows) < MAX_ROWS:
                    rel = os.path.relpath(e.path, folder)
                    rows.append([rel, kind, flag_text(a), size, 1 if kind == "File" else 0,
                                 st.st_mtime, explain(e.name, kind, names)])
                    if kind == "Folder":
                        row_owners = owners + (len(rows) - 1,)
                else:
                    truncated = True
            if kind == "File":
                for i in owners:
                    rows[i][3] += size
                    rows[i][4] += 1
            elif kind == "Folder":
                deeper = listing and recursive
                if deeper or row_owners or hidden_here or under_hidden:  # hidden folders are always sized
                    subdirs.append((e.path, deeper, row_owners, under_hidden or hidden_here))
        stack.extend(reversed(subdirs))
    rows.sort(key=lambda r: r[0].lower())
    return {"rows": rows, "errors": errors, "hidden_bytes": hidden_bytes, "truncated": truncated}
