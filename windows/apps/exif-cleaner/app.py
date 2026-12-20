"""EXIF Cleaner — remove location and camera metadata in bulk."""
import core
from smallapps_win.images import FILETYPES, output_dir
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    if v["mode"] not in core.MODES:
        fail("Choose what to remove.")
    stats = core.WalkStats()
    paths = core.collect_images(v["files"], v["folder"], bool(v["recursive"]), v["out"], core.OUT_NAMES, stats)
    skipped = stats.links + stats.skipped
    out = output_dir(v["out"], paths[0], "cleaned")
    rows, ok, located = [], 0, 0
    for p in paths:
        try:
            dest, removed = core.clean_file(p, out, v["mode"])
            ok += 1
            located += "location" in removed
            rows.append([p.name, dest.name, ", ".join(removed) or "nothing found"])
        except ValueError as e:
            rows.append([p.name, f"Skipped: {e}", ""])
    return Result(items=[("Photos cleaned", f"{ok} of {len(paths)}"), ("Had a location", str(located)),
                         ("Folder", str(out))],
                  columns=["Photo", "Saved as", "Removed"], rows=rows,
                  note="JPG photos keep their exact picture quality. Your original files are unchanged."
                  + (f" {skipped} subfolder(s) were not searched: links/junctions, the output folder, or 'cleaned' "
                     "folders from earlier runs." if skipped else "")
                  + (f" {stats.unreadable} folder(s) could not be read and were left out." if stats.unreadable else "")
                  + (f" {len(paths) - ok} file(s) were skipped (see the table)." if ok < len(paths) else ""))


SPEC = {
    "slug": "exif-cleaner",
    "name": "EXIF Cleaner",
    "tagline": "Remove location and camera metadata in bulk",
    "button": "Clean",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("mode", "What to remove", "select", value=core.MODES[0], options=core.MODES),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
