"""Image Grayscale Converter — convert photos to black and white."""
import core
from smallapps_win.images import FILETYPES, collect, output_dir, run_batch
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    t = int(number(v["threshold"], "Threshold", integer=True, minimum=1, maximum=254))
    out = output_dir(v["out"], paths[0], v["style"].split(" (")[0].lower())
    rows, ok = run_batch(paths, out, lambda p: (core.convert(p, v["style"], t), p.suffix.lower(), 92))
    return Result(items=[("Images converted", f"{ok} of {len(paths)}"), ("Folder", str(out))],
                  columns=["Image", "Saved as", "Size", "File size"], rows=rows)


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
        Input("threshold", "Black and white threshold (1-254, for scans)", value="128"),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
