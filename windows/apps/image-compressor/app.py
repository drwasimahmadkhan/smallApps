"""Image Compressor — reduce photo size with quality control."""
import core
from smallapps_win.images import FILETYPES, collect, output_dir, size_text
from smallapps_win.spec import Input, Result, fail, number

FORMATS = {"Same as original": None, "JPG": ".jpg", "WebP": ".webp"}


def compute(v: dict) -> Result:
    if v["format"] not in FORMATS:
        fail("Choose a format to save as.")
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    q = int(number(v["quality"], "Quality", integer=True, minimum=10, maximum=100))
    side = int(number(v["max_side"] or "0", "Longest side", integer=True, minimum=0, maximum=20000))
    if 0 < side < 16:
        fail("Longest side must be 0 (keep size) or at least 16 px.")
    out = output_dir(v["out"], paths[0], "compressed")
    rows, before, after, ok = [], 0, 0, 0
    for p in paths:
        try:
            dest, old, new, kept = core.compress(p, out, q, side, FORMATS[v["format"]], bool(v["strip"]))
        except ValueError as e:
            rows.append([p.name, f"Skipped: {e}", "", ""])
            continue
        ok += 1
        before += old
        after += new
        if kept:
            change = "kept original (already small)"
        elif new >= old:
            change = f"+{(new / old - 1) * 100:.0f}% (not smaller)" if old else "—"
        else:
            change = f"-{(1 - new / old) * 100:.0f}%"
        rows.append([p.name, dest.name, f"{size_text(old)} → {size_text(new)}", change])
    saved = (1 - after / before) * 100 if before else 0
    return Result(items=[("Images", f"{ok} of {len(paths)}"), ("Before", size_text(before)),
                         ("After", size_text(after)), ("Saved", f"{saved:.0f}%"), ("Folder", str(out))],
                  columns=["Image", "Saved as", "Size", "Change"], rows=rows)


SPEC = {
    "slug": "image-compressor",
    "name": "Image Compressor",
    "tagline": "Reduce photo size with quality control",
    "button": "Compress",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("quality", "Quality (10-100, 75 is a good balance)", value="75"),
        Input("max_side", "Limit longest side to (px, 0 = keep size)", value="2560"),
        Input("format", "Save as", "select", value="Same as original", options=list(FORMATS)),
        Input("strip", "Remove camera details and location (smaller, more private)", "check", value=True),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
