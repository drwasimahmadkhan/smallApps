"""Empty Folder Cleaner — find and remove empty folders safely."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    if not v["folder"].strip():
        fail("Choose a folder.")
    root = Path(v["folder"].strip())
    found = core.find_empty(root, v["junk"])
    rows = [[str(p.relative_to(root))] for p in found]
    if v["remove"] and found:
        n = core.remove(found)
        return Result(items=[("Folders removed", str(n))], columns=["Removed folder"], rows=rows)
    return Result(items=[("Empty folders found", str(len(found)))], columns=["Empty folder"], rows=rows,
                  note="Preview only. Tick 'Remove them' to delete these empty folders.")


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
