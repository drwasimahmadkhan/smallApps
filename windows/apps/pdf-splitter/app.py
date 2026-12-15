"""PDF Splitter — split a PDF by pages or ranges."""
from pathlib import Path

import core
from smallapps_win.files import split_paths, unique_path
from smallapps_win.pdf import open_pdf
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    total = len(open_pdf(src).pages)
    every = int(number(v["every"] or "1", "N", integer=True, minimum=1, maximum=10000))
    groups = core.plan(total, v["mode"], every, v["ranges"])
    out_dir = Path(v["out"].strip()) if v["out"].strip() else unique_path(src.with_name(f"{src.stem} parts"))
    files = core.split(src, out_dir, groups)
    return Result(items=[("Files created", str(len(files))), ("Folder", str(out_dir))],
                  columns=["File", "Pages"], rows=[[f.name, len(g)] for f, g in zip(files, groups)])


SPEC = {
    "slug": "pdf-splitter",
    "name": "PDF Splitter",
    "tagline": "Split a PDF by pages or ranges",
    "button": "Split",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=[("PDF files", "*.pdf")]),
        Input("mode", "Split into", "select", value="Every page", options=["Every page", "Every N pages", "Custom ranges"]),
        Input("every", "N (for every N pages)", value="2"),
        Input("ranges", "Custom ranges, one file each (e.g. 1-3; 4-6; 7-)", value="1-3; 4-"),
        Input("out", "Save into folder (empty = a new folder next to the PDF)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
