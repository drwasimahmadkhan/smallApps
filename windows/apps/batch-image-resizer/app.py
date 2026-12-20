"""Batch Image Resizer — resize many images at once."""
import core
from smallapps_win.images import FILETYPES, FORMATS, open_image, output_dir, run_batch
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    mode = v["mode"]
    if mode not in core.MODES:
        fail("Choose how to resize.")
    if v["format"] not in ("Same as original", *FORMATS):
        fail("Choose the format to save as.")
    paths, skipped = core.collect_images(v["files"], v["folder"], bool(v["recursive"]), v["out"], core.OUT_NAMES)
    tw = int(number(v["width"], "Width", integer=True, minimum=1, maximum=20000)) if "width" in mode else 0
    th = int(number(v["height"], "Height", integer=True, minimum=1, maximum=20000)) if "height" in mode else 0
    pct = number(v["percent"], "Percent", minimum=1, maximum=1000) if mode == core.MODES[4] else 100
    q = int(number(v["quality"], "Quality", integer=True, minimum=10, maximum=100))
    out = output_dir(v["out"], paths[0], "resized")

    small = []

    def work(p):
        src = open_image(p)
        img = core.resize(src, mode, tw, th, pct, bool(v["upscale"]))
        if not v["upscale"] and img.width <= src.width and img.height <= src.height and (
                mode != core.MODES[1] and core.new_size(src.width, src.height, mode, tw, th, pct, True)[0] > src.width
                or mode == core.MODES[1] and (src.width < tw or src.height < th)):
            small.append(p.name)
        suffix = FORMATS.get(v["format"], p.suffix.lower())
        return core.fit_depth(img, suffix), suffix, q

    rows, ok = run_batch(paths, out, work)
    notes = []
    if small:
        notes.append(f"{len(small)} image(s) were smaller than the target and were not enlarged "
                     "(tick 'Allow making small images bigger' to enlarge them).")
    if skipped:
        notes.append(f"{skipped} subfolder(s) were not searched: links/junctions, the output folder, or "
                     "'resized' folders from earlier runs.")
    note = " ".join(notes)
    return Result(items=[("Images resized", f"{ok} of {len(paths)}"), ("Skipped", str(len(paths) - ok)),
                         ("Folder", str(out))],
                  columns=["Image", "Saved as", "New size", "File size"], rows=rows, note=note)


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
