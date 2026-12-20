"""Photo Renamer by EXIF Date — rename photos to their taken date."""
import datetime as dt

import core
from smallapps_win.images import FILETYPES, collect
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    prefix = (v["prefix"] or "").strip()
    if prefix and prefix[-1] not in " -_.":
        prefix += " "  # 'Murree trip' -> 'Murree trip 2024-05-06 ...'
    moves = core.plan(paths, v["pattern"], v["no_date"], prefix)
    rows = [[str(o.name), n.name if n else "(unchanged)", why] for o, n, why in moves]
    todo = sum(1 for _, n, _ in moves if n)
    if v["apply"] and todo:
        log = paths[0].parent / f"rename log {dt.datetime.now():%Y-%m-%d %H%M%S}.txt"
        errors: dict = {}
        n, bad = core.apply(moves, log, errors)
        rows = [[str(o.name), (f"NOT RENAMED: {errors[o]}" if o in errors else nn.name) if nn else "(unchanged)", why]
                for o, nn, why in moves]
        return Result(items=[("Photos renamed", str(n)), ("Could not rename", str(bad)),
                             ("Undo list", str(log) if n else "—")],
                      columns=["Old name", "New name", "Date from"], rows=rows,
                      note=("The undo list holds each old and new full path. " if n else "")
                           + ("Photos marked NOT RENAMED were left as they were." if bad else ""))
    no_date = sum(1 for _, _, why in moves if why == "no date taken")
    return Result(items=[("Photos to rename", str(todo)), ("Unchanged", str(len(moves) - todo)),
                         ("Without a date taken", str(no_date))],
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
        Input("prefix", "Prefix (optional, e.g. 'Murree trip')", help="A space is added after it"),
        Input("no_date", "Photos without a date taken", "select", value=core.NO_DATE[0], options=core.NO_DATE),
        Input("apply", "Rename now", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
