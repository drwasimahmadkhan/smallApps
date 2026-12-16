"""Thumbnail Generator — make thumbnails for a folder."""
from pathlib import Path

import core
from smallapps_win.images import FILETYPES, FORMATS, collect, output_dir, run_batch
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    if v["format"] not in FORMATS:
        fail("Choose a format to save as.")
    size = int(number(v["size"], "Longest side", integer=True, minimum=16, maximum=4000))
    tag = core.check_tag(v["suffix"])
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    folder = (v["folder"] or "").strip().strip('"')
    if folder:
        paths = core.skip_own_output(paths, Path(folder))
        if not paths:
            fail("The folder only holds thumbnails made earlier.")
    suffix = FORMATS[v["format"]]
    out = output_dir(v["out"], paths[0], "thumbnails")

    def work(p):
        img = core.thumbnail(p, size, bool(v["square"]))
        return img, f"{tag}{suffix}", 85

    rows, ok = run_batch(paths, out, work)
    total = sum((out / r[1]).stat().st_size for r in rows if not r[1].startswith("Skipped") and (out / r[1]).exists())
    from smallapps_win.images import size_text
    return Result(items=[("Thumbnails", f"{ok} of {len(paths)}"), ("Total size", size_text(total)), ("Folder", str(out))],
                  columns=["Image", "Thumbnail", "Size", "File size"], rows=rows)


SPEC = {
    "slug": "thumbnail-generator",
    "name": "Thumbnail Generator",
    "tagline": "Make thumbnails for a folder",
    "button": "Make thumbnails",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("size", "Longest side (px)", value="300", help="Small pictures are never enlarged"),
        Input("square", "Crop to a square", "check", value=False),
        Input("format", "Save as", "select", value="JPG", options=list(FORMATS)),
        Input("suffix", "Add to file names", value="_thumb"),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
