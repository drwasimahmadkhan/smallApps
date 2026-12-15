"""Thumbnail Generator — make thumbnails for a folder."""
import core
from smallapps_win.images import FILETYPES, FORMATS, collect, output_dir, run_batch
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    size = int(number(v["size"], "Size", integer=True, minimum=16, maximum=4000))
    suffix = FORMATS[v["format"]]
    tag = v["suffix"].strip()
    out = output_dir(v["out"], paths[0], "thumbnails")

    def work(p):
        img = core.thumbnail(p, size, bool(v["square"]))
        return img, (f"{tag}{suffix}" if tag else suffix), 85

    rows, ok = run_batch(paths, out, work)
    return Result(items=[("Thumbnails", f"{ok} of {len(paths)}"), ("Folder", str(out))],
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
        Input("size", "Longest side (px)", value="300"),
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
