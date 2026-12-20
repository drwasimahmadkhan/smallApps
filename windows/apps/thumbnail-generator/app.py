"""Thumbnail Generator — make thumbnails for a folder."""
from pathlib import Path

import core
from smallapps_win.images import FILETYPES, FORMATS, collect, output_dir, run_batch
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    if v["format"] not in FORMATS:
        fail("Choose a format to save as.")
    size = int(number(v["size"], "Longest side", integer=True, minimum=16, maximum=4000))
    tag = core.check_tag(v["suffix"])
    chosen = (v["out"] or "").strip().strip('"')
    if chosen and Path(chosen).exists() and not Path(chosen).is_dir():
        fail(f"The save folder is a file, not a folder: {chosen}")
    # Thumbnails from earlier runs ("thumbnails", "thumbnails (2)"... or the chosen save folder) are left out,
    # so a re-run with subfolders does not make thumbnails of thumbnails.
    paths = collect(v["files"], v["folder"], bool(v["recursive"]), skip=[chosen] if chosen else [],
                    skip_names=[core.OWN_FOLDER])
    folder = (v["folder"] or "").strip().strip('"')
    suffix = FORMATS[v["format"]]
    # With a folder, "thumbnails" goes inside it (not into whichever subfolder holds the first picture).
    out = output_dir(v["out"], Path(folder) / "x" if folder else paths[0], "thumbnails")

    def work(p):
        img = core.thumbnail(p, size, bool(v["square"]))
        return img, f"{tag}{suffix}", 85

    rows, ok = run_batch(paths, out, work)
    if folder:  # same names in different subfolders: show where each picture came from
        for row, p in zip(rows, paths):
            row[0] = core.shown_name(p, Path(folder))
    total = sum((out / r[1]).stat().st_size for r in rows if not r[1].startswith("Skipped") and (out / r[1]).exists())
    from smallapps_win.images import size_text
    return Result(items=[("Thumbnails", f"{ok} of {len(paths)}"), ("Total size", size_text(total)), ("Folder", str(out))],
                  columns=["Image", "Thumbnail", "Size", "File size"], rows=rows,
                  note="Thumbnails are new files; your pictures are unchanged. Photos taken sideways are turned "
                       "upright, and camera details (EXIF, GPS) are not copied into the thumbnails.")


SPEC = {
    "slug": "thumbnail-generator",
    "name": "Thumbnail Generator",
    "tagline": "Make thumbnails for a folder",
    "button": "Make thumbnails",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("size", "Longest side (px)", value="300", help="Small pictures are never enlarged"),
        Input("square", "Crop to a square", "check", value=False),
        Input("format", "Save as", "select", value="JPG", options=list(FORMATS)),
        Input("suffix", "Add to file names", value="_thumb"),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
