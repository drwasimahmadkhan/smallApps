"""Recycle Bin Reporter — size and age of recycle bin contents."""
import os
import string
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, InputError, Result, fail, human_size

THIS_PC, CHOSEN = "This computer's Recycle Bin (every drive)", "A Recycle Bin folder I choose"


def my_sid() -> str | None:
    try:
        done = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, timeout=15,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return None
    return core.sid_from_whoami(done.stdout.decode("oem", errors="replace"))


def this_pc_records() -> tuple[list[Path], list[str]]:
    """$I records of the signed-in user on every drive, and the drives that have a Recycle Bin."""
    if os.name != "nt":
        fail("Reading this computer's Recycle Bin works on Windows only. Choose a Recycle Bin folder instead.")
    import ctypes

    sid = my_sid()
    k32 = ctypes.windll.kernel32
    present = k32.GetLogicalDrives()            # one bit for each drive letter in use
    letters = [c for i, c in enumerate(string.ascii_uppercase) if present >> i & 1]
    old_mode = k32.SetErrorMode(1)              # an empty card reader must not pop up "insert a disk"
    paths, drives = [], []
    try:
        for letter in letters:
            root = Path(f"{letter}:\\$Recycle.Bin")
            try:
                if not root.is_dir():
                    continue
            except OSError:
                continue
            drives.append(f"{letter}:")
            folder = root / sid if sid else root
            if sid and not folder.is_dir():
                continue  # nothing deleted on this drive yet
            try:
                paths += core.records(folder)
            except InputError:  # not readable (for example another user's bin): skip that drive
                continue
    finally:
        k32.SetErrorMode(old_mode)
    return paths, drives


def compute(v: dict, now_utc: datetime | None = None) -> Result:
    now_utc = now_utc or datetime.now(timezone.utc).replace(tzinfo=None)
    older = core.min_age(v.get("older", "0"))
    sort = v.get("sort") or core.SORTS[0]
    where = v.get("where") or THIS_PC
    if where == CHOSEN:
        paths, drives = core.records(need_folder(v.get("folder"), "Recycle Bin folder")), []
    elif where == THIS_PC:
        paths, drives = this_pc_records()
    else:
        fail("Choose which Recycle Bin to read.")
    items, bad = core.read_items(paths)
    chosen, rows, buckets, types = core.report(items, now_utc, older, sort, to_local)
    total = sum(i.size for i in chosen)
    lines = [("Space used", human_size(total)), ("Items", f"{len(chosen):,}")]
    if chosen:
        oldest = min(chosen, key=lambda i: i.deleted)
        lines.append(("Oldest item", f"{core.age_days(oldest, now_utc):,} days ago"))
    lines += [(label, f"{n:,} items, {human_size(size)}") for label, n, size in buckets]
    if types:
        lines.append(("Biggest kinds", ", ".join(f"{k} {human_size(s)}" for k, (_, s) in types[:3])))
    notes = ["Read only: nothing was deleted or restored. Empty the Recycle Bin from its right-click menu."]
    if older:
        notes.append(f"Only items deleted more than {older} days ago are counted.")
    if bad:
        notes.append(f"{bad} record(s) could not be read and were left out.")
    if drives:
        notes.append("Drives with a Recycle Bin: " + ", ".join(drives) + ".")
    table = [[r[0], r[1], human_size(r[2]), r[3], r[4], r[5]] for r in rows]
    return Result(items=lines, columns=["Deleted on", "Days ago", "Size", "Kind", "Original location", "Note"],
                  rows=table, note=" ".join(notes))


def to_local(utc: datetime) -> datetime:
    """UTC to this computer's clock time (Windows' own time-zone setting, no extra data needed)."""
    return utc.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)


SPEC = {
    "slug": "recycle-bin-reporter",
    "name": "Recycle Bin Reporter",
    "tagline": "Size and age of recycle bin contents",
    "button": "Report",
    "inputs": [
        Input("where", "Recycle Bin", "select", value=THIS_PC, options=[THIS_PC, CHOSEN]),
        Input("folder", "Recycle Bin folder", "folder",
              help="For a copied bin or another drive: X:\\$Recycle.Bin or the S-1-5-... folder inside it"),
        Input("older", "Only items deleted more than (days) ago", value="0", help="0 = everything"),
        Input("sort", "List", "select", value=core.SORTS[0], options=core.SORTS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
