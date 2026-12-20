"""Photo Collage Builder — grid collage from photos."""
from pathlib import Path

import core
from smallapps_win.files import output_file
from smallapps_win.images import FILETYPES, collect, save_image, size_text
from smallapps_win.spec import Input, Result, fail, number

SIZE_NAMES = list(core.SIZES)
SAVE = [("JPG picture", "*.jpg"), ("PNG picture", "*.png")]


def compute(v: dict) -> Result:
    paths = collect(v["files"], v["folder"], False)
    if (v["folder"] or "").strip():
        picked = {str(p).lower() for p in collect(v["files"], "", False)} if (v["files"] or "").strip() else set()
        paths = [p for p in paths if not core.is_own_output(p) or str(p).lower() in picked]
        if not paths:
            fail("The folder only holds collages made earlier. Choose a folder of photos.")
    if v["size"] not in core.SIZES:
        fail("Choose a collage size.")
    size = core.SIZES[v["size"]] or core.parse_size(v["custom"])
    cols, rows = core.parse_grid(v["grid"], len(paths))
    gap = number(v["gap"], "Gap between photos", integer=True, minimum=0, maximum=500)
    background = core.parse_color(v["background"])
    if v["fit"] not in core.FITS:
        fail("Choose how photos fit their cells.")
    core.spans(size[0], cols, gap), core.spans(size[1], rows, gap)  # refuse cramped grids before any work
    suffix = Path((v["out"] or "").strip().strip('"')).suffix.lower()
    ext = suffix if suffix in (".png", ".jpeg") else ".jpg"
    base = output_file(v["out"], paths[0].parent / "collage.jpg", ext)
    table, skipped_all, n = [], [], 0
    for canvas, used, skipped in core.collages(paths, size, cols, rows, gap, background, v["fit"] == core.FITS[0]):
        skipped_all += skipped
        if canvas is None:
            continue
        n += 1
        dest = base if n == 1 else core.unique_path(base.with_name(f"{base.stem} {n}{base.suffix}"))
        save_image(canvas, dest, 92)
        table.append([dest.name, len(used), f"{canvas.width}×{canvas.height}", size_text(dest.stat().st_size),
                      ", ".join(used)])
    if not table:
        fail("None of the photos could be opened: " + "; ".join(skipped_all))
    placed = sum(r[1] for r in table)
    notes = []
    if len(table) > 1:
        notes.append(f"{len(paths)} photos do not fit one {cols}×{rows} grid, so {len(table)} collages were made.")
    empty = len(table) * cols * rows - placed
    if empty:
        notes.append(f"{empty} cell(s) on the last collage are left as background.")
    if skipped_all:
        notes.append("Skipped: " + "; ".join(skipped_all))
    return Result(items=[("Collages", str(len(table))), ("Photos placed", f"{placed} of {len(paths)}"),
                         ("Grid", f"{cols} columns × {rows} rows"), ("Saved as", str(base))],
                  columns=["File", "Photos", "Size", "File size", "Photos used"], rows=table, note=" ".join(notes))


SPEC = {
    "slug": "photo-collage-builder",
    "name": "Photo Collage Builder",
    "tagline": "Grid collage from photos",
    "button": "Make collage",
    "inputs": [
        Input("files", "Photos (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of photos", "folder", help="Photos are placed in name order"),
        Input("grid", "Grid (columns x rows)", value="Auto", help="e.g. 3x3. Auto fits all photos in one collage"),
        Input("size", "Collage size", "select", value=SIZE_NAMES[0], options=SIZE_NAMES),
        Input("custom", "Custom size (width x height, pixels)", value="2000 x 1500"),
        Input("gap", "Gap between photos (pixels)", value="10", help="Also used as the outer border. 0 = no gaps"),
        Input("background", "Gap and background colour", value="white", help="A name like white or black, or #RRGGBB"),
        Input("fit", "Photos in their cells", "select", value=core.FITS[0], options=core.FITS),
        Input("out", "Save as (empty = collage.jpg next to the photos)", "savefile", filetypes=SAVE),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
