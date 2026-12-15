"""File Organizer by Date — move photos and files into year/month folders."""
from collections import Counter
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    if not v["folder"].strip():
        fail("Choose a folder.")
    src = Path(v["folder"].strip())
    dest = Path(v["dest"].strip()) if v["dest"].strip() else src
    moves = core.plan(src, v["layout"], v["exif"], v["recursive"])
    counts = Counter(sub for _, sub in moves)
    rows = [[str(p.relative_to(src)), sub] for p, sub in moves]
    if v["apply"] and moves:
        n = core.apply(dest, moves, v["copy"])
        return Result(items=[("Files " + ("copied" if v["copy"] else "moved"), str(n)), ("Folders", str(len(counts)))],
                      columns=["File", "Folder"], rows=rows)
    return Result(items=[("Files found", str(len(moves))), ("Folders to create", str(len(counts)))],
                  columns=["File", "Folder"], rows=rows, note="Preview only. Tick 'Organize now' to apply.")


def confirm(v: dict):
    if v["apply"]:
        return f"{'Copy' if v['copy'] else 'Move'} the files into date folders as shown?"
    return None


SPEC = {
    "slug": "file-organizer-by-date",
    "name": "File Organizer by Date",
    "tagline": "Move photos and files into year/month folders",
    "button": "Organize",
    "inputs": [
        Input("folder", "Source folder", "folder"),
        Input("dest", "Destination folder (optional)", "folder", help="Default: the source folder"),
        Input("layout", "Folder layout", "select", "Year / Month", ["Year / Month", "Year-Month (one level)", "Year"]),
        Input("exif", "Use photo 'date taken' when available", "check", True),
        Input("recursive", "Include subfolders", "check", False),
        Input("copy", "Copy instead of move", "check", False),
        Input("apply", "Organize now", "check", False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
