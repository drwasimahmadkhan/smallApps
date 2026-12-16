"""Image Compressor — reduce photo size with quality control."""
from pathlib import Path

import core

from smallapps_win.files import unique_path
from smallapps_win.images import FILETYPES, size_text
from smallapps_win.spec import Input, Result, fail, number

FORMATS = {"Same as original": None, "JPG": ".jpg", "WebP": ".webp"}


def compute(v: dict) -> Result:
    if v["format"] not in FORMATS:
        fail("Choose a format to save as.")
    q = int(number(v["quality"], "Quality", integer=True, minimum=10, maximum=100))
    side = int(number(v["max_side"] or "0", "Longest side", integer=True, minimum=0, maximum=20000))
    if 0 < side < 16:
        fail("Longest side must be 0 (keep size) or at least 16 px.")
    out_text = (v["out"] or "").strip().strip('"')
    chosen = Path(out_text) if out_text else None
    paths = core.gather(v["files"], v["folder"], bool(v["recursive"]), chosen)
    folder = (v["folder"] or "").strip().strip('"')
    out = chosen or unique_path((Path(folder) if folder else paths[0][0].parent) / core.OUT_NAME)
    try:
        out.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        fail(f"Cannot make the folder {out} ({e.strerror or e}).")
    rows, before, after, ok = [], 0, 0, 0
    for p, rel in paths:
        shown = str(rel / p.name) if rel != Path() else p.name
        try:
            dest, old, new, kept = core.compress(p, out / rel, q, side, FORMATS[v["format"]], bool(v["strip"]))
        except ValueError as e:
            rows.append([shown, f"Skipped: {e}", "", ""])
            continue
        except OSError as e:
            rows.append([shown, f"Skipped: could not read or write ({e.strerror or e})", "", ""])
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
        rows.append([shown, str(dest.relative_to(out)), f"{size_text(old)} → {size_text(new)}", change])
    saved = (1 - after / before) * 100 if before else 0
    saved_text = f"{saved:.0f}%" if saved >= 0 else f"none (the files grew {-saved:.0f}%)"
    return Result(items=[("Images", f"{ok} of {len(paths)}"), ("Before", size_text(before)),
                         ("After", size_text(after)), ("Saved", saved_text), ("Folder", str(out))],
                  columns=["Image", "Saved as", "Size", "Change"], rows=rows)


SPEC = {
    "slug": "image-compressor",
    "name": "Image Compressor",
    "tagline": "Reduce photo size with quality control",
    "button": "Compress",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False,
              help="Subfolders are copied into the output; earlier 'compressed' folders are skipped"),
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
