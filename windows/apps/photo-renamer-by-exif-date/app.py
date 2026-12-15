"""Photo Renamer by EXIF Date — rename photos to their taken date."""
import datetime as dt

import core
from smallapps_win.images import FILETYPES, collect
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    moves = core.plan(paths, v["pattern"], v["no_date"], v["prefix"].strip())
    rows = [[str(o.name), n.name if n else "(unchanged)", why] for o, n, why in moves]
    todo = sum(1 for _, n, _ in moves if n)
    if v["apply"] and todo:
        log = paths[0].parent / f"rename log {dt.datetime.now():%Y-%m-%d %H%M%S}.txt"
        n = core.apply(moves, log)
        return Result(items=[("Photos renamed", str(n)), ("Undo list", str(log))],
                      columns=["Old name", "New name", "Date from"], rows=rows)
    return Result(items=[("Photos to rename", str(todo)), ("Unchanged", str(len(moves) - todo))],
                  columns=["Old name", "New name", "Date from"], rows=rows,
                  note="Preview only. Tick 'Rename now' to apply." if todo else "Nothing to rename.")


def confirm(v: dict):
    return "Rename the photos as shown in the preview?" if v["apply"] else None


SPEC = {
    "slug": "photo-renamer-by-exif-date",
    "name": "Photo Renamer by EXIF Date",
    "tagline": "Rename photos to their taken date",
    "button": "Rename",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("pattern", "Name pattern", "select", value="2024-05-06 07.08.09", options=list(core.PATTERNS)),
        Input("prefix", "Prefix (optional, e.g. 'Murree trip ')"),
        Input("no_date", "Photos without a date taken", "select", value=core.NO_DATE[0], options=core.NO_DATE),
        Input("apply", "Rename now", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
