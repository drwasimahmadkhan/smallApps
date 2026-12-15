"""Contact Sheet Maker — one sheet with many photo previews."""
import core
from smallapps_win.files import unique_path
from smallapps_win.images import FILETYPES, collect, output_dir, save_image, size_text
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    cols = int(number(v["cols"], "Columns", integer=True, minimum=1, maximum=20))
    cell = int(number(v["cell"], "Preview size", integer=True, minimum=60, maximum=1000))
    per = int(number(v["per_sheet"], "Photos per sheet", integer=True, minimum=1, maximum=500))
    out = output_dir(v["out"], paths[0], "contact sheets")
    ext = ".jpg" if v["format"] == "JPG" else ".png"
    rows, skipped_all = [], []
    for k, (sheet, used, skipped) in enumerate(core.sheets(paths, cols, cell, per, bool(v["captions"]),
                                                           v["title"].strip()), 1):
        dest = save_image(sheet, unique_path(out / f"contact sheet {k:02d}{ext}"), 90)
        rows.append([dest.name, len(used), f"{sheet.width}×{sheet.height}", size_text(dest.stat().st_size)])
        skipped_all += skipped
    note = f"Skipped unreadable files: {', '.join(skipped_all)}" if skipped_all else ""
    return Result(items=[("Sheets", str(len(rows))), ("Folder", str(out))],
                  columns=["Sheet", "Photos", "Size", "File size"], rows=rows, note=note)


SPEC = {
    "slug": "contact-sheet-maker",
    "name": "Contact Sheet Maker",
    "tagline": "One sheet with many photo previews",
    "button": "Make sheets",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("cols", "Columns", value="5"),
        Input("cell", "Preview size (px)", value="240"),
        Input("per_sheet", "Photos per sheet", value="30"),
        Input("captions", "Show file names", "check", value=True),
        Input("title", "Title at the top (optional)"),
        Input("format", "Save as", "select", value="JPG", options=["JPG", "PNG"]),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
