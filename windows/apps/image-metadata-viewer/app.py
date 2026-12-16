"""Image Metadata Viewer — view EXIF and file info."""
import core
from pathlib import Path

from smallapps_win.files import output_file, split_paths
from smallapps_win.images import FILETYPES, IMAGE_EXT
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "image", suffixes=IMAGE_EXT)[0]
    if src.stat().st_size == 0:
        fail(f"{src.name} is empty (0 bytes).")
    try:
        items, rows = core.read(src, bool(v.get("maker", False)))
    except ValueError as e:
        fail(str(e))
    note = ""
    if any(k == "Location" for k, _ in items):
        note = "This photo contains its location. Use EXIF Cleaner before sharing it if that matters."
    elif not rows:
        note = "No EXIF metadata in this file."
    if (v.get("csv") or "").strip():
        dest = core.save_csv(items, rows, output_file(v["csv"], src.with_suffix(".csv"), ".csv"))
        note = (note + " " if note else "") + f"Saved to {dest}."
    return Result(items=items, columns=["Group", "Tag", "Value"], rows=rows, note=note)


SPEC = {
    "slug": "image-metadata-viewer",
    "name": "Image Metadata Viewer",
    "tagline": "View EXIF and file info",
    "button": "Show details",
    "inputs": [
        Input("file", "Image", "file", filetypes=FILETYPES),
        Input("maker", "Include the camera maker's private note (MakerNote)", "check", value=False),
        Input("csv", "Also save as a CSV file (optional)", "savefile", filetypes=[("CSV files", "*.csv")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
