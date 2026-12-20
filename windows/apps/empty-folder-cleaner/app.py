"""Empty Folder Cleaner — find and remove empty folders safely."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    folder = (v["folder"] or "").strip().strip('"')
    if not folder:
        fail("Choose a folder.")
    root = Path(folder)
    if v["remove"] and root.is_dir() and root.resolve() == Path(root.resolve().anchor):
        fail("Choose a folder inside the drive, not the whole drive. Programs keep some empty folders on purpose.")
    found = core.find_empty(root, v["junk"])
    rows = [[str(p.relative_to(root)), _depth(p, root)] for p in found]
    found_set = set(found)
    top = sum(1 for p in found if p.parent not in found_set)
    if v["remove"] and found:
        n, bad = core.remove(found)
        note = f"{bad} folder(s) could not be removed (in use, no permission, or no longer empty)." if bad else ""
        return Result(items=[("Folders removed", str(n)), ("Could not remove", str(bad)),
                             ("Top-level empty folders", str(top))],
                      columns=["Removed folder", "Depth"], rows=rows, note=note)
    note = "Preview only. Tick 'Remove them' to delete these empty folders." if found else "No empty folders found."
    return Result(items=[("Empty folders found", str(len(found))), ("Top-level empty folders", str(top))],
                  columns=["Empty folder", "Depth"], rows=rows, note=note)


def _depth(p: Path, root: Path) -> int:
    return len(p.relative_to(root).parts)


def confirm(v: dict):
    return "Delete the empty folders found? Only folders with no files inside are removed." if v["remove"] else None


SPEC = {
    "slug": "empty-folder-cleaner",
    "name": "Empty Folder Cleaner",
    "tagline": "Find and remove empty folders safely",
    "button": "Scan",
    "inputs": [
        Input("folder", "Folder", "folder"),
        Input("junk", "Treat Thumbs.db / desktop.ini as empty", "check", True),
        Input("remove", "Remove them", "check", False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
