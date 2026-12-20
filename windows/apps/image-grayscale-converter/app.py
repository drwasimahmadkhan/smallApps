"""Image Grayscale Converter — convert photos to black and white."""
import core
from smallapps_win.images import FILETYPES, collect, output_dir, run_batch
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    style = v["style"]
    if style not in core.STYLES:
        fail("Choose a style.")
    t = 128
    if style == core.STYLES[1]:
        t = int(number(v["threshold"], "Threshold", integer=True, minimum=1, maximum=254))
    auto = bool(v.get("auto", False))
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    out = output_dir(v["out"], paths[0], style.split(" (")[0].lower())
    def work(p):
        img, exif = core.convert(p, style, t, auto)
        return img, p.suffix.lower(), 92, exif

    rows, ok = run_batch(paths, out, work)
    return Result(items=[("Images converted", f"{ok} of {len(paths)}"), ("Skipped", str(len(paths) - ok)),
                         ("Folder", str(out))],
                  columns=["Image", "Saved as", "Size", "File size"], rows=rows,
                  note="Your originals are unchanged. Camera details and the date taken are kept.")


SPEC = {
    "slug": "image-grayscale-converter",
    "name": "Image Grayscale Converter",
    "tagline": "Convert photos to black and white",
    "button": "Convert",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("style", "Style", "select", value=core.STYLES[0], options=core.STYLES),
        Input("threshold", "Black and white threshold (1-254, for scans)", value="128",
              help="Pixels at least this bright become white; used by the black and white style only"),
        Input("auto", "Stretch contrast (good for faded scans)", "check", value=False),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
