"""Icon Converter (ICO) — make .ico files from PNG."""
import core
from smallapps_win.files import unique_path
from smallapps_win.images import FILETYPES, collect, output_dir
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    if v["shape"] not in core.SHAPES:
        fail("Choose what to do with non-square images.")
    sizes = core.parse_sizes(v["sizes"])
    paths = collect(v["files"], v["folder"], False)
    out = output_dir(v["out"], paths[0], "icons") if (len(paths) > 1 or (v["out"] or "").strip()) else paths[0].parent
    rows, ok, upscaled = [], 0, 0
    for p in paths:
        try:
            dest, src_side = core.make_ico(p, unique_path(out / f"{p.stem}.ico"), sizes, v["shape"] == core.SHAPES[0])
            ok += 1
            upscaled += src_side < max(sizes)
            rows.append([p.name, str(dest), f"{src_side}px source" + (" (enlarged, may look soft)" if src_side < max(sizes) else "")])
        except ValueError as e:
            rows.append([p.name, f"Skipped: {e}", ""])
    note = (f"{upscaled} picture(s) were smaller than {max(sizes)} px and were enlarged; "
            "use a bigger source for crisp large icons.") if upscaled else ""
    return Result(items=[("Icons made", f"{ok} of {len(paths)}"), ("Sizes", ", ".join(map(str, sizes))),
                         ("Folder", str(out))],
                  columns=["Image", "Icon", "Source"], rows=rows, note=note)


SPEC = {
    "slug": "icon-converter-ico",
    "name": "Icon Converter (ICO)",
    "tagline": "Make .ico files from PNG",
    "button": "Make icons",
    "inputs": [
        Input("files", "Images (PNG with transparency works best)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("sizes", "Sizes inside the icon (px)", value="16 24 32 48 64 128 256"),
        Input("shape", "Non-square images", "select", value="Pad to square", options=core.SHAPES),
        Input("out", "Save into folder (empty = next to the image)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
