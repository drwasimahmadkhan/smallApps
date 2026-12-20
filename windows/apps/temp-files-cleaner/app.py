"""Temp Files Cleaner — clear temp folders safely."""
import os
import time

import core
from smallapps_win.files import WalkStats
from smallapps_win.spec import Input, Result, human_size


def compute(v: dict, env: dict | None = None, now: float | None = None) -> Result:
    env = dict(os.environ) if env is None else env
    now = time.time() if now is None else now
    folders = core.folders_for(v.get("which") or core.MINE, v.get("other", ""), env)
    older = core.days(v.get("days", "2"))
    stats = WalkStats()
    items, newer = core.scan(folders, older, now, stats)
    deleting = bool(v.get("delete"))
    removed_dirs = 0
    if deleting:
        core.delete(items, older, now)
        if v.get("empty_dirs"):
            removed_dirs = core.remove_empty(folders, older, now, [i.path for i in items if i.result == core.DELETED])
    done = [i for i in items if i.result == core.DELETED]
    kept = [i for i in items if deleting and i.result != core.DELETED]
    total = sum(i.size for i in items)
    if deleting:
        items_out = [("Space freed", human_size(sum(i.size for i in done))), ("Files deleted", f"{len(done):,}"),
                     ("Could not delete (in use)", f"{len(kept):,}"), ("Empty folders removed", f"{removed_dirs:,}")]
    else:
        items_out = [("Space you can free", human_size(total)), ("Old files found", f"{len(items):,}"),
                     ("Newer files left alone", f"{newer:,}")]
    rows = []
    for i in items:
        try:
            rel = str(i.path.relative_to(i.root))
        except ValueError:
            rel = str(i.path)
        rows.append([str(i.root), rel, human_size(i.size), f"{i.age_days:.0f}", i.result or "would be deleted"])
    notes = []
    if not deleting:
        notes.append("Preview only, nothing was deleted. Tick 'Delete them' to clear these files."
                     if items else "No old files found.")
    elif kept:
        notes.append("Files in use stay until the program using them closes; try again after a restart.")
    if stats.unreadable:
        notes.append(f"{stats.unreadable} place(s) could not be read (no permission; the Windows temp folder "
                     "needs 'Run as administrator').")
    if stats.links:
        notes.append(f"{stats.links} link(s) or junction(s) were not followed.")
    return Result(items=items_out, columns=["Temp folder", "File", "Size", "Age (days)", "Result"], rows=rows,
                  note=" ".join(notes))


def confirm(v: dict):
    if v.get("delete"):
        return ("Delete the old files found in the temp folder? They cannot be brought back from the Recycle Bin. "
                "Files in use are left alone.")
    return None


SPEC = {
    "slug": "temp-files-cleaner",
    "name": "Temp Files Cleaner",
    "tagline": "Clear temp folders safely",
    "button": "Scan",
    "inputs": [
        Input("which", "Temp folder", "select", value=core.MINE, options=core.CHOICES),
        Input("other", "Another temp folder", "folder", help="Only folders named like temp or tmp are accepted"),
        Input("days", "Only files older than (days)", value="2",
              help="Files a program made or changed more recently are left alone. 0 = every file not in use"),
        Input("delete", "Delete them", "check", value=False),
        Input("empty_dirs", "Also remove folders left empty", "check", value=True),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
