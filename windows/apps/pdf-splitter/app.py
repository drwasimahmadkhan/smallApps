"""PDF Splitter — split a PDF by pages or ranges."""
from pathlib import Path

import core
from smallapps_win.files import split_paths, unique_path
from smallapps_win.pdf import open_pdf
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    mode = v["mode"]
    if mode not in core.MODES:
        fail("Choose how to split the PDF.")
    every = int(number(v["every"] or "1", "N", integer=True, minimum=1, maximum=10000)) if mode == core.MODES[1] else 1
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    reader = open_pdf(src)
    total = len(reader.pages)
    titles = None
    if mode == core.MODES[3]:
        parts = core.chapters(reader)
        titles, groups = [t for t, _ in parts], [g for _, g in parts]
    else:
        groups = core.plan(total, mode, every, v["ranges"])
    if mode == core.MODES[0] and total == 1:
        fail("This PDF has only one page, so there is nothing to split.")
    chosen = (v["out"] or "").strip().strip('"')
    out_dir = Path(chosen) if chosen else unique_path(src.with_name(f"{src.stem} parts"))
    if out_dir.exists() and not out_dir.is_dir():
        fail(f"The save folder is a file, not a folder: {out_dir}")
    files = core.split(src, out_dir, groups, titles)
    used = len({i for g in groups for i in g})
    note = ""
    if mode == core.MODES[2] and len(groups) == 1 and "," in v["ranges"]:
        note = ("Everything went into one file because the ranges are separated by commas. "
                "Separate them with ; to get one file for each range.")
    return Result(items=[("Files created", str(len(files))), ("Folder", str(out_dir)),
                         ("Pages in the PDF", str(total)), ("Pages not in any file", str(total - used))],
                  columns=["File", "Pages"], rows=[[f.name, len(g)] for f, g in zip(files, groups)], note=note)


SPEC = {
    "slug": "pdf-splitter",
    "name": "PDF Splitter",
    "tagline": "Split a PDF by pages or ranges",
    "button": "Split",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=[("PDF files", "*.pdf")]),
        Input("mode", "Split into", "select", value=core.MODES[0], options=core.MODES),
        Input("every", "N (for every N pages)", value="2"),
        Input("ranges", "Custom ranges, one file each (e.g. 1-3; 4-6; 7-)", value="1-3; 4-"),
        Input("out", "Save into folder (empty = a new folder next to the PDF)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
