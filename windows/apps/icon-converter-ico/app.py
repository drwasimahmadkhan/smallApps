"""Icon Converter (ICO) — make .ico files from PNG."""
import core
from smallapps_win.files import unique_path
from smallapps_win.images import FILETYPES, collect, output_dir
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    paths = collect(v["files"], v["folder"], False)
    sizes = core.parse_sizes(v["sizes"])
    out = output_dir(v["out"], paths[0], "icons") if (len(paths) > 1 or v["out"].strip()) else paths[0].parent
    rows, ok = [], 0
    for p in paths:
        try:
            dest = core.make_ico(p, unique_path(out / f"{p.stem}.ico"), sizes, v["shape"] == "Pad to square")
            ok += 1
            rows.append([p.name, str(dest)])
        except ValueError as e:
            rows.append([p.name, f"Skipped: {e}"])
    return Result(items=[("Icons made", f"{ok} of {len(paths)}"), ("Sizes", ", ".join(map(str, sizes)))],
                  columns=["Image", "Icon"], rows=rows)


SPEC = {
    "slug": "icon-converter-ico",
    "name": "Icon Converter (ICO)",
    "tagline": "Make .ico files from PNG",
    "button": "Make icons",
    "inputs": [
        Input("files", "Images (PNG with transparency works best)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("sizes", "Sizes inside the icon (px)", value="16 24 32 48 64 128 256"),
        Input("shape", "Non-square images", "select", value="Pad to square", options=["Pad to square", "Crop the middle"]),
        Input("out", "Save into folder (empty = next to the image)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
