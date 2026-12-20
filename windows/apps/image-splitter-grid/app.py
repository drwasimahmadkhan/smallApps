"""Image Splitter (grid) — split an image into tiles."""
import math

import core
from smallapps_win.files import unique_path
from smallapps_win.images import FILETYPES, collect, open_image, output_dir, save_image
from smallapps_win.spec import Input, InputError, Result, fail, number


def compute(v: dict) -> Result:
    naming = v.get("naming") or core.NAMING[0]
    if naming not in core.NAMING:
        fail("Choose how to name the tiles.")
    rows_n = int(number(v["rows"], "Rows", integer=True, minimum=1, maximum=50))
    cols_n = int(number(v["cols"], "Columns", integer=True, minimum=1, maximum=50))
    if rows_n * cols_n == 1:
        fail("Choose more than one tile (at least 2 rows or 2 columns).")
    paths = collect(v["files"], "", False)
    out = output_dir(v["out"], paths[0], "tiles")
    table, tiles = [], 0
    for p in paths:
        try:
            img = core.keep_depth(open_image(p))
            grid = core.boxes(img.width, img.height, rows_n, cols_n)
        except (ValueError, InputError) as e:  # unreadable, or too small for this grid
            table.append([p.name, f"Skipped: {e}", ""])
            continue
        for k, box in enumerate(grid):
            name = core.tile_name(p.stem, k, rows_n, cols_n, naming)
            dest = save_image(img.crop(box), unique_path(out / f"{name}{p.suffix.lower()}"), 95)
            table.append([p.name, dest.name, f"{box[2] - box[0]}×{box[3] - box[1]}"])
            tiles += 1
    note = ("Post the tiles in number order (post 01 first)." if naming == core.NAMING[1]
            else "For an Instagram grid, post the tiles from the last one to the first.")
    if naming == core.NAMING[1]:
        g = math.gcd(cols_n * 3, rows_n * 4)
        note += (" Instagram's profile grid shows posts as 3:4 portraits, so for a seamless grid start from an "
                 f"image {cols_n * 3 // g}:{rows_n * 4 // g} in shape (each tile 3:4, for example 1080×1440).")
    return Result(items=[("Tiles", str(tiles)), ("Grid", f"{rows_n} rows × {cols_n} columns"), ("Folder", str(out))],
                  columns=["Image", "Tile", "Size"], rows=table, note=note)


SPEC = {
    "slug": "image-splitter-grid",
    "name": "Image Splitter (grid)",
    "tagline": "Split an image into tiles",
    "button": "Split",
    "inputs": [
        Input("files", "Images", "files", filetypes=FILETYPES),
        Input("rows", "Rows", value="3"),
        Input("cols", "Columns", value="3"),
        Input("naming", "Tile names", "select", value=core.NAMING[0], options=core.NAMING),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
