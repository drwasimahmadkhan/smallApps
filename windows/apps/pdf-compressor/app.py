"""PDF Compressor — shrink PDF file size by resampling pictures and tidying the file."""
from pathlib import Path

import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result, fail

PDF = [("PDF files", "*.pdf"), ("All files", "*.*")]


def compute(v: dict) -> Result:
    paths = split_paths(v["files"], "PDF files", suffixes=(".pdf",))
    if len(paths) > 200:
        fail("Choose at most 200 PDF files at a time.")
    image_settings = core.settings(v["preset"], v["dpi"], v["quality"])
    out_text = (v["out"] or "").strip().strip('"')
    out_dir = Path(out_text) if out_text else None
    if out_dir is not None and not out_dir.is_dir():
        fail(f"Folder not found: {out_dir}")
    table, done, before, after = core.run_all(paths, out_dir, image_settings, bool(v["gray"]), bool(v["strip"]))
    note = ("New files are saved as 'name (compressed).pdf'; the originals are not changed. Open one before "
            "deleting anything: pictures are resampled, so check that small print in scans is still readable.")
    if image_settings is None:
        note = "Lossless: pictures were not touched. " + note
    return Result(items=[("Space saved", core.size_text(before - after) + f" ({core.saved_percent(before, after)})"),
                         ("Files made smaller", f"{done:,} of {len(paths):,}"),
                         ("Before", core.size_text(before)), ("After", core.size_text(after))],
                  columns=["File", "Pages", "Before", "After", "Saved", "Pictures", "Note"], rows=table, note=note)


SPEC = {
    "slug": "pdf-compressor",
    "name": "PDF Compressor",
    "tagline": "Shrink PDF file size",
    "button": "Compress",
    "inputs": [
        Input("files", "PDF files", "files", filetypes=PDF),
        Input("preset", "How much", "select", value=core.BALANCED, options=list(core.PRESETS)),
        Input("dpi", "Custom: picture resolution (dpi)", value="120", help="36 to 600; 150 prints well, 100 is fine on screens"),
        Input("quality", "Custom: JPEG quality (10-95)", value="70"),
        Input("gray", "Make colour pictures black-and-white (grey) as well", "check", value=False,
              help="Much smaller for scanned letters and forms"),
        Input("strip", "Remove document information (author, program, dates)", "check", value=False),
        Input("out", "Save into folder (empty = next to each PDF)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
