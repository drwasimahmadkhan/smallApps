"""Image Border Adder — add borders to many photos."""
import core
from smallapps_win.images import FILETYPES, collect, output_dir, run_batch
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    if v["unit"] not in core.UNITS:
        fail("Choose a unit for the border size.")
    shape = v.get("shape") or core.SHAPES[0]
    if shape not in core.SHAPES:
        fail("Choose a border shape.")
    if v["unit"] == "pixels":
        value = number(v["size"], "Border size", integer=True, minimum=1, maximum=2000)
    else:
        value = number(v["size"], "Border size (%)", minimum=0.1, maximum=50)
    color = core.parse_color(v["color"])
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    out = output_dir(v["out"], paths[0], "with border")
    rows, ok = run_batch(paths, out,
                         lambda p: (core.add_border(p, value, v["unit"], color, shape), p.suffix.lower(), 92))
    return Result(items=[("Images", f"{ok} of {len(paths)}"), ("Colour", "#%02x%02x%02x" % color),
                         ("Folder", str(out))],
                  columns=["Image", "Saved as", "Size", "File size"], rows=rows)


SPEC = {
    "slug": "image-border-adder",
    "name": "Image Border Adder",
    "tagline": "Add borders to many photos",
    "button": "Add border",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("size", "Border size", value="3"),
        Input("unit", "Unit", "select", value=core.UNITS[0], options=core.UNITS),
        Input("shape", "Shape", "select", value=core.SHAPES[0], options=core.SHAPES),
        Input("color", "Colour (name or hex)", value="white", help="Example: white, black, cream, #1e90ff"),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
