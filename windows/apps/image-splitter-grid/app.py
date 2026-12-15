"""Image Splitter (grid) — split an image into tiles."""
import core
from smallapps_win.files import unique_path
from smallapps_win.images import FILETYPES, collect, open_image, output_dir, save_image
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    paths = collect(v["files"], "", False)
    rows_n = int(number(v["rows"], "Rows", integer=True, minimum=1, maximum=50))
    cols_n = int(number(v["cols"], "Columns", integer=True, minimum=1, maximum=50))
    out = output_dir(v["out"], paths[0], "tiles")
    table = []
    for p in paths:
        try:
            img = open_image(p)
        except ValueError as e:
            table.append([p.name, f"Skipped: {e}", ""])
            continue
        for k, box in enumerate(core.boxes(img.width, img.height, rows_n, cols_n)):
            r, c = divmod(k, cols_n)
            dest = save_image(img.crop(box), unique_path(out / f"{p.stem} r{r + 1}c{c + 1}{p.suffix.lower()}"), 95)
            table.append([p.name, dest.name, f"{box[2] - box[0]}×{box[3] - box[1]}"])
    return Result(items=[("Tiles", str(sum(1 for t in table if not t[1].startswith("Skipped")))), ("Folder", str(out))],
                  columns=["Image", "Tile", "Size"], rows=table,
                  note="For an Instagram grid, post the tiles from the last one to the first.")


SPEC = {
    "slug": "image-splitter-grid",
    "name": "Image Splitter (grid)",
    "tagline": "Split an image into tiles",
    "button": "Split",
    "inputs": [
        Input("files", "Images", "files", filetypes=FILETYPES),
        Input("rows", "Rows", value="3"),
        Input("cols", "Columns", value="3"),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
