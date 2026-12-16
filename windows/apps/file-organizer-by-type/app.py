"""File Organizer by Type — sort a messy folder into subfolders by file type."""
from collections import Counter
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    if not (v["folder"] or "").strip().strip('"'):
        fail("Choose a folder.")
    folder = Path(v["folder"].strip().strip('"'))
    moves = core.plan(folder, v["other"])
    counts = Counter(cat for _, cat in moves)
    rows = [[p.name, cat] for p, cat in moves]
    items = [("Files to organize", str(len(moves)))] + [(c, str(n)) for c, n in counts.most_common()]
    if v["apply"] and moves:
        n, failed = core.apply(folder, moves)
        bad = set(failed)
        rows = [[name, "Not moved (in use or no permission)" if name in bad else cat] for name, cat in rows]
        note = f"{len(failed)} file(s) could not be moved." if failed else ""
        return Result(items=[("Files moved", str(n))] + items[1:], columns=["File", "Moved to"], rows=rows, note=note)
    note = "Preview only. Tick 'Move the files' to organize." if moves else "No files to organize in this folder."
    return Result(items=items, columns=["File", "Goes to"], rows=rows, note=note)


def confirm(v: dict):
    return "Move the files into type folders as shown? Files with the same name are kept as 'name (2)'." if v["apply"] else None


SPEC = {
    "slug": "file-organizer-by-type",
    "name": "File Organizer by Type",
    "tagline": "Sort a messy folder into subfolders by file type",
    "button": "Organize",
    "inputs": [
        Input("folder", "Folder to organize", "folder", help="Only files directly in this folder are moved. Unfinished downloads, Office "
                                                             "lock files (~$...), links and system files stay."),
        Input("other", "Also move unknown types into 'Other'", "check", True),
        Input("apply", "Move the files", "check", False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
