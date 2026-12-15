"""Photo Rotator by EXIF — fix sideways photos in bulk."""
import core
from smallapps_win.images import FILETYPES, collect, output_dir
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    q = int(number(v["quality"], "Quality", integer=True, minimum=50, maximum=100))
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
    items = [("Photos fixed", f"{fixed} of {len(paths)}")]
    if out:
        items.append(("Folder", str(out)))
    return Result(items=items, columns=["Photo", "Was", "Saved as"], rows=rows,
                  note="" if fixed else "Every photo is already upright. Nothing was saved.")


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
