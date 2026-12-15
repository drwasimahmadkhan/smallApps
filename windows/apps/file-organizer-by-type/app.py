"""File Organizer by Type — sort a messy folder into subfolders by file type."""
from collections import Counter
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    if not v["folder"].strip():
        fail("Choose a folder.")
    folder = Path(v["folder"].strip())
    moves = core.plan(folder, v["other"])
    counts = Counter(cat for _, cat in moves)
    rows = [[p.name, cat] for p, cat in moves]
    items = [("Files to organize", str(len(moves)))] + [(c, str(n)) for c, n in counts.most_common()]
    if v["apply"] and moves:
        core.apply(folder, moves)
        return Result(items=[("Files moved", str(len(moves)))] + items[1:], columns=["File", "Moved to"], rows=rows)
    return Result(items=items, columns=["File", "Goes to"], rows=rows, note="Preview only. Tick 'Move the files' to organize.")


def confirm(v: dict):
    return "Move the files into type folders as shown? Files with the same name are kept as 'name (1)'." if v["apply"] else None


SPEC = {
    "slug": "file-organizer-by-type",
    "name": "File Organizer by Type",
    "tagline": "Sort a messy folder into subfolders by file type",
    "button": "Organize",
    "inputs": [
        Input("folder", "Folder to organize", "folder", help="Only files directly in this folder are moved."),
        Input("other", "Also move unknown types into 'Other'", "check", True),
        Input("apply", "Move the files", "check", False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
