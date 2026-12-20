"""Build Artifact Cleaner — remove build and cache folders."""
import os
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail, human_size


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"], "projects folder")
    if v["kind"] not in core.KINDS:
        fail("Choose which kinds of folders to look for.")
    extra = core.parse_extra(v["extra"])
    found, skipped = core.find(Path(folder), v["kind"], extra)
    rows, total, freed, deleted, failed, problems = [], 0, 0, 0, 0, []
    for f in found:
        rel = os.path.relpath(f["path"], folder)
        if f["keep"]:
            rows.append([f["kind"], rel, "-", "-", f["why"], "Kept"])
            continue
        size, files = core.tree_size(f["path"])
        total += size
        status = "Found"
        if v["delete"]:
            errs = core.remove_tree(f["path"])
            if errs:
                failed += 1
                status = f"Failed: {errs[0]}" + (f" (+{len(errs) - 1} more)" if len(errs) > 1 else "")
                problems.append(rel)
                after, _ = core.tree_size(f["path"]) if os.path.exists(f["path"]) else (0, 0)
                freed += size - after
            else:
                deleted += 1
                freed += size
                status = "Deleted"
        rows.append([f["kind"], rel, human_size(size), f"{files:,}", f["why"], status])
    count = sum(1 for f in found if not f["keep"])
    notes = []
    if not count:
        notes.append("No build or cache folders found.")
    elif not v["delete"]:
        notes.append("Nothing was deleted. Check the list, then tick 'Delete these folders' and run again.")
    else:
        notes.append(f"Deleted {deleted} folder(s)." + (f" {failed} could not be fully deleted (a file in use "
                                                         "or no permission): " + ", ".join(problems[:5]) if failed else ""))
    if skipped:
        notes.append(f"{skipped} link(s), junction(s) or unreadable folder(s) were not entered.")
    notes.append("Your tools make these folders again on the next build or test run. node_modules is left to "
                 "Node Modules Cleaner.")
    items = [("Space freed" if v["delete"] else "Space you can free", human_size(freed if v["delete"] else total)),
             ("Folders found", str(count)), ("Deleted", str(deleted)), ("Could not delete", str(failed))]
    return Result(items=items, columns=["Kind", "Folder", "Size", "Files", "Why", "Status"], rows=rows,
                  note=" ".join(notes))


def confirm(v: dict):
    if v["delete"]:
        return ("Permanently delete every build and cache folder found (not to the Recycle Bin)? "
                "Run once without ticking Delete first to see the list.")
    return None


SPEC = {
    "slug": "build-artifact-cleaner",
    "name": "Build Artifact Cleaner",
    "tagline": "Remove build and cache folders",
    "button": "Scan",
    "inputs": [
        Input("folder", "Projects folder", "folder", help="Your code folder, e.g. C:\\Users\\you\\source"),
        Input("kind", "Look for", "select", "All kinds", options=core.KINDS),
        Input("extra", "Extra folder names (optional)", value="",
              help="Also remove folders with these exact names, e.g. .cache, out"),
        Input("delete", "Delete these folders", "check", False,
              help="Leave unticked to only list them. bin, obj, build, dist and target are only taken next to "
                   "the project file that makes them."),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
