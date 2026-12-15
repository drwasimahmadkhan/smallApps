"""Image Metadata Viewer — view EXIF and file info."""
import core
from smallapps_win.files import split_paths
from smallapps_win.images import FILETYPES, IMAGE_EXT
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "image", suffixes=IMAGE_EXT)[0]
    try:
        items, rows = core.read(src)
    except ValueError as e:
        fail(str(e))
    note = ""
    if any(k == "Location" for k, _ in items):
        note = "This photo contains its location. Use EXIF Cleaner before sharing it if that matters."
    elif not rows:
        note = "No EXIF metadata in this file."
    return Result(items=items, columns=["Group", "Tag", "Value"], rows=rows, note=note)


SPEC = {
    "slug": "image-metadata-viewer",
    "name": "Image Metadata Viewer",
    "tagline": "View EXIF and file info",
    "button": "Show details",
    "inputs": [Input("file", "Image", "file", filetypes=FILETYPES)],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
