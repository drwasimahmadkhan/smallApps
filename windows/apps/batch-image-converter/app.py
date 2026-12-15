"""Batch Image Converter — convert images between JPG, PNG and WebP."""
import core
from smallapps_win.images import FILETYPES, FORMATS, collect, output_dir, run_batch
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    q = int(number(v["quality"], "Quality", integer=True, minimum=10, maximum=100))
    suffix = FORMATS[v["format"]]
    out = output_dir(v["out"], paths[0], f"converted {v['format']}")

    def work(p):
        img, exif = core.convert(p, bool(v["keep"]))
        return img, suffix, q, exif

    rows, ok = run_batch(paths, out, work)
    note = "Transparent areas become white in JPG and BMP." if v["format"] in ("JPG", "BMP") else ""
    return Result(items=[("Images converted", f"{ok} of {len(paths)}"), ("Folder", str(out))],
                  columns=["Image", "Saved as", "Size", "File size"], rows=rows, note=note)


SPEC = {
    "slug": "batch-image-converter",
    "name": "Batch Image Converter",
    "tagline": "Convert images between JPG, PNG and WebP",
    "button": "Convert",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("format", "Convert to", "select", value="JPG", options=list(FORMATS)),
        Input("quality", "JPG/WebP quality (10-100)", value="90"),
        Input("keep", "Keep camera details (EXIF)", "check", value=True),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
