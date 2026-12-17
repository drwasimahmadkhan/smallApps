"""Batch Image Converter — convert images between JPG, PNG and WebP."""
import core
from smallapps_win.images import FILETYPES, FORMATS, output_dir, run_batch
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    if v["format"] not in FORMATS:
        fail(f"Choose a format to convert to: {', '.join(FORMATS)}.")
    stats = core.WalkStats()
    paths = core.collect_images(v["files"], v["folder"], bool(v["recursive"]), v["out"], core.OUT_NAMES, stats)
    q = int(number(v["quality"], "JPG/WebP quality", integer=True, minimum=10, maximum=100))
    suffix = FORMATS[v["format"]]
    out = output_dir(v["out"], paths[0], f"converted {v['format']}")

    def work(p):
        img, exif = core.convert(p, bool(v["keep"]), suffix)
        return img, suffix, q, exif

    rows, ok = run_batch(paths, out, work)
    done = [(p, r) for p, r in zip(paths, rows) if not r[1].startswith("Skipped")]  # rows follow `paths`
    before = sum(p.stat().st_size for p, _ in done if p.exists())
    after = sum((out / r[1]).stat().st_size for _, r in done if (out / r[1]).exists())
    notes = []
    if v["format"] in ("JPG", "BMP"):
        notes.append("Transparent areas become white in JPG and BMP.")
    if any(p.suffix.lower() == ".gif" for p in paths):
        notes.append("Animated GIFs keep their first frame only.")
    if stats.links or stats.skipped:
        notes.append(f"{stats.links + stats.skipped} subfolder(s) or link(s) were not searched: links/junctions, "
                     "the output folder, or 'converted …' folders from earlier runs.")
    if stats.unreadable:
        notes.append(f"{stats.unreadable} folder(s) could not be read and were left out.")
    if ok < len(paths):
        notes.append(f"{len(paths) - ok} image(s) could not be converted (see the table); the sizes count only "
                     "the converted ones.")
    return Result(items=[("Images converted", f"{ok} of {len(paths)}"), ("Folder", str(out)),
                         ("Total size before → after", f"{_size(before)} → {_size(after)}")],
                  columns=["Image", "Saved as", "Size", "File size"], rows=rows, note=" ".join(notes))


def _size(n):
    from smallapps_win.images import size_text
    return size_text(n)


SPEC = {
    "slug": "batch-image-converter",
    "name": "Batch Image Converter",
    "tagline": "Convert images between JPG, PNG and WebP",
    "button": "Convert",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("format", "Convert to", "select", value="JPG", options=list(FORMATS)),
        Input("quality", "JPG/WebP quality (10-100)", value="90"),
        Input("keep", "Keep camera details (EXIF)", "check", value=True),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
