"""Contact Sheet Maker — one sheet with many photo previews."""
import core
from smallapps_win.files import unique_path
from smallapps_win.images import FILETYPES, collect, output_dir, save_image, size_text
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    cols = int(number(v["cols"], "Columns", integer=True, minimum=1, maximum=20))
    cell = int(number(v["cell"], "Preview size", integer=True, minimum=60, maximum=1000))
    per = int(number(v["per_sheet"], "Photos per sheet", integer=True, minimum=1, maximum=500))
    if v["format"] not in ("JPG", "PNG", "PDF (one page per sheet)"):
        fail("Choose JPG, PNG or PDF.")
    title = (v["title"] or "").strip()
    core.check_size(per, cols, cell, bool(v["captions"]), bool(title))
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    if (v["folder"] or "").strip():
        picked = {str(p).lower() for p in collect(v["files"], "", False)} if (v["files"] or "").strip() else set()
        paths = [p for p in paths if not core.is_own_output(p) or str(p).lower() in picked]
        if not paths:
            fail("The folder only holds contact sheets made earlier. Choose a folder of photos.")
    out = output_dir(v["out"], paths[0], "contact sheets")
    pdf = v["format"].startswith("PDF")
    ext = ".jpg" if v["format"] == "JPG" else ".png"
    rows, skipped_all, pages, placed = [], [], [], 0
    for k, (sheet, used, skipped) in enumerate(core.sheets(paths, cols, cell, per, bool(v["captions"]), title), 1):
        skipped_all += skipped
        placed += len(used)
        if pdf:
            pages.append(sheet)
            rows.append([f"page {k}", len(used), f"{sheet.width}×{sheet.height}", ""])
            continue
        dest = save_image(sheet, unique_path(out / f"contact sheet {k:02d}{ext}"), 90)
        rows.append([dest.name, len(used), f"{sheet.width}×{sheet.height}", size_text(dest.stat().st_size)])
    if pdf and pages:
        dest = unique_path(out / "contact sheets.pdf")
        tmp = dest.with_name(dest.name + ".part")
        pages[0].save(tmp, "PDF", save_all=True, append_images=pages[1:], resolution=150)
        tmp.replace(dest)
        for r in rows:
            r[0] = f"{dest.name}, {r[0]}"
        rows[-1][3] = size_text(dest.stat().st_size)
    note = f"Skipped unreadable files: {', '.join(skipped_all)}" if skipped_all else ""
    return Result(items=[("Sheets", str(len(rows))), ("Photos placed", f"{placed} of {len(paths)}"), ("Folder", str(out))],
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
        Input("format", "Save as", "select", value="JPG", options=["JPG", "PNG", "PDF (one page per sheet)"]),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
