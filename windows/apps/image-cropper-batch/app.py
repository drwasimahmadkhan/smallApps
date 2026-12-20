"""Image Cropper (batch) — crop many images to one aspect ratio."""
import core
from smallapps_win.files import unique_path
from smallapps_win.images import FILETYPES, collect, output_dir, save_image, size_text
from smallapps_win.spec import Input, InputError, Result, fail, number


def compute(v: dict) -> Result:
    label = v.get("ratio") or next(iter(core.RATIOS))
    if label not in core.RATIOS:
        fail("Choose a ratio.")
    rw, rh = core.RATIOS[label] or core.parse_ratio(v.get("custom"))
    anchor = v.get("anchor") or core.ANCHORS[0]
    if anchor not in core.ANCHORS:
        fail("Choose which part to keep.")
    width = int(number(v.get("width") or "0", "Resize to width", integer=True, minimum=0, maximum=20000))
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    out = output_dir(v["out"], paths[0], "cropped")
    rows, ok = [], 0
    for p in paths:
        try:
            img, note, exif = core.crop(p, rw, rh, anchor, width)
            dest = save_image(img, unique_path(out / (p.stem + p.suffix.lower())), 92, exif)
        except (ValueError, InputError) as e:  # a failed save (InputError) skips this photo, not the batch
            rows.append([p.name, f"Skipped: {e}", "", "", ""])
            continue
        ok += 1
        rows.append([p.name, dest.name, f"{img.width}×{img.height}", size_text(dest.stat().st_size), note or "—"])
    return Result(items=[("Images cropped", f"{ok} of {len(paths)}"), ("Ratio", f"{rw:g}:{rh:g}"),
                         ("Kept part", anchor), ("Folder", str(out))],
                  columns=["Image", "Saved as", "New size", "File size", "Note"], rows=rows,
                  note="Your originals are unchanged. Photos are turned upright first, so portrait phone "
                       "photos are cropped the way you see them.")


SPEC = {
    "slug": "image-cropper-batch",
    "name": "Image Cropper (batch)",
    "tagline": "Crop many images to one ratio",
    "button": "Crop",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("ratio", "Ratio", "select", value=next(iter(core.RATIOS)), options=list(core.RATIOS)),
        Input("custom", "Custom ratio (width:height)", value="16:9", help="Used only when Ratio is Custom"),
        Input("anchor", "Keep which part", "select", value=core.ANCHORS[0], options=core.ANCHORS,
              help="Top or left keeps heads in group photos; centre suits most pictures"),
        Input("width", "Resize to width (px, 0 = keep full size)", value="0",
              help="For example 1080 for Instagram; small images are never enlarged"),
        Input("out", "Save into folder (empty = a new 'cropped' folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
