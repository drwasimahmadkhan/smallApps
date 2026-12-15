"""Batch Image Resizer — resize many images at once."""
import core
from smallapps_win.images import FILETYPES, FORMATS, collect, open_image, output_dir, run_batch
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    mode = v["mode"]
    tw = int(number(v["width"], "Width", integer=True, minimum=1, maximum=20000)) if "width" in mode else 0
    th = int(number(v["height"], "Height", integer=True, minimum=1, maximum=20000)) if "height" in mode else 0
    pct = number(v["percent"], "Percent", minimum=1, maximum=1000) if mode == core.MODES[4] else 100
    q = int(number(v["quality"], "Quality", integer=True, minimum=10, maximum=100))
    out = output_dir(v["out"], paths[0], "resized")

    def work(p):
        img = core.resize(open_image(p), mode, tw, th, pct, bool(v["upscale"]))
        return img, FORMATS.get(v["format"], p.suffix.lower()), q

    rows, ok = run_batch(paths, out, work)
    return Result(items=[("Images resized", f"{ok} of {len(paths)}"), ("Folder", str(out))],
                  columns=["Image", "Saved as", "New size", "File size"], rows=rows)


SPEC = {
    "slug": "batch-image-resizer",
    "name": "Batch Image Resizer",
    "tagline": "Resize many images at once",
    "button": "Resize",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("mode", "Resize to", "select", value=core.MODES[0], options=core.MODES),
        Input("width", "Width (px)", value="1920"),
        Input("height", "Height (px)", value="1080"),
        Input("percent", "Percent", value="50"),
        Input("upscale", "Allow making small images bigger", "check", value=False),
        Input("format", "Save as", "select", value="Same as original", options=["Same as original", *FORMATS]),
        Input("quality", "JPG/WebP quality (10-100)", value="90"),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
