"""Photo Rotator by EXIF — fix sideways photos in bulk."""
import core
from smallapps_win.images import FILETYPES, collect, output_dir
from pathlib import Path

from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    q = int(number(v["quality"], "JPG quality", integer=True, minimum=50, maximum=100))
    chosen = (v["out"] or "").strip().strip('"')
    if chosen and Path(chosen).exists() and not Path(chosen).is_dir():
        fail(f"The save folder is a file, not a folder: {chosen}")
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    rows, fixed, out = [], 0, None
    for p in paths:
        try:
            o = core.orientation(p)
            if o == 1:
                rows.append([p.name, "already upright", ""])
                continue
            out = out or output_dir(v["out"], paths[0], "upright")
            dest = core.fix(p, out, q)
            fixed += 1
            rows.append([p.name, core.NAMES.get(o, str(o)), dest.name])
        except ValueError as e:
            rows.append([p.name, f"Skipped: {e}", ""])
    upright = sum(1 for r in rows if r[1] == "already upright")
    items = [("Photos fixed", f"{fixed} of {len(paths)}"), ("Already upright", str(upright)),
             ("Folder", str(out) if out else "—")]
    note = "Every photo is already upright. Nothing was saved." if not fixed else (
        "Fixed copies are saved in a new folder; your originals are unchanged.")
    return Result(items=items, columns=["Photo", "Fix applied", "Saved as"], rows=rows, note=note)


SPEC = {
    "slug": "photo-rotator-by-exif",
    "name": "Photo Rotator by EXIF",
    "tagline": "Fix sideways photos in bulk",
    "button": "Fix photos",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("quality", "JPG quality (50-100)", value="95"),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
