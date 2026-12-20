"""Node Modules Cleaner — delete node_modules folders to free space."""
import os
import time
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, human_size, number


def compute(v: dict, now: float | None = None) -> Result:
    folder = need_folder(v["folder"], "projects folder")
    days = number(v["days"], "Only projects not changed for (days)", integer=True, minimum=0, maximum=36500)
    min_mb = number(v["min_mb"], "Only folders bigger than (MB)", minimum=0, maximum=1024 * 1024)
    now = time.time() if now is None else now
    found, skipped = core.find(Path(folder))
    listed, left_out = [], 0
    for f in found:
        f["activity"] = core.last_activity(f["project"]) or _mtime(f["path"])
        f["age"] = core.age_days(f["activity"], now)
        if days and (f["age"] is None or f["age"] < days):
            left_out += 1
            continue
        f["size"], f["files"] = core.tree_size(f["path"])
        if f["size"] < min_mb * 1024 * 1024:
            left_out += 1
            continue
        listed.append(f)
    listed.sort(key=lambda f: (-f["size"], f["path"].lower()))
    rows, total, freed, deleted, failed, kept = [], 0, 0, 0, 0, 0
    for f in listed:
        rel = os.path.relpath(f["project"], folder)
        status = "Found"
        if not f["has_package"]:
            status = "Kept: no package.json next to it (may be installed tools)"
            kept += 1
        else:
            total += f["size"]
            if v["delete"]:
                errs = core.remove_tree(f["path"])
                if errs:
                    failed += 1
                    status = f"Failed: {errs[0]}" + (f" (+{len(errs) - 1} more)" if len(errs) > 1 else "")
                    left, _ = core.tree_size(f["path"]) if os.path.exists(f["path"]) else (0, 0)
                    freed += f["size"] - left
                else:
                    deleted += 1
                    freed += f["size"]
                    status = "Deleted"
        age = "-" if f["age"] is None else f"{f['age']:,} days"
        rows.append([core.project_name(f["project"]), rel, human_size(f["size"]), f"{f['files']:,}",
                     core.when(f["activity"]), age, status])
    notes = []
    if not found:
        notes.append("No node_modules folders found.")
    if left_out:
        notes.append(f"{left_out} node_modules folder(s) were left out by your days or size limit.")
    if v["delete"] and listed:
        notes.append(f"Deleted {deleted}." + (f" {failed} could not be fully deleted (a file in use, e.g. by an "
                                              "editor or a running dev server)." if failed else ""))
    elif listed:
        notes.append("Nothing was deleted. Tick 'Delete these node_modules folders' to delete the ones marked Found.")
    if kept:
        notes.append(f"{kept} folder(s) without a package.json were only listed.")
    if skipped:
        notes.append(f"{skipped} link(s), junction(s) or unreadable folder(s) were not entered.")
    notes.append("Run npm install (or yarn / pnpm install) in a project to get its node_modules back.")
    return Result(items=[("Space freed" if v["delete"] else "Space you can free", human_size(freed if v["delete"] else total)),
                         ("Folders listed", str(len(listed))), ("Deleted", str(deleted)), ("Could not delete", str(failed))],
                  columns=["Project", "Folder", "Size", "Files", "Last changed", "Unused for", "Status"],
                  rows=rows, note=" ".join(notes))


def _mtime(p: str) -> float:
    try:
        return os.stat(p).st_mtime
    except OSError:
        return 0.0


def confirm(v: dict):
    if v["delete"]:
        return ("Permanently delete the node_modules folders that match (not to the Recycle Bin)? "
                "You can get each back with npm install.")
    return None


SPEC = {
    "slug": "node-modules-cleaner",
    "name": "Node Modules Cleaner",
    "tagline": "Delete node_modules folders to free space",
    "button": "Scan",
    "inputs": [
        Input("folder", "Projects folder", "folder"),
        Input("days", "Only projects not changed for (days)", value="30",
              help="0 = every project. 'Changed' means your own files, not node_modules"),
        Input("min_mb", "Only folders bigger than (MB)", value="0"),
        Input("delete", "Delete these node_modules folders", "check", False, help="Leave unticked to only list them"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
