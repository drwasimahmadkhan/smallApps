"""PDF Merger — combine PDFs in any order."""
from pathlib import Path

import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result, fail

PDF = [("PDF files", "*.pdf")]


def compute(v: dict) -> Result:
    paths = split_paths(v["files"], "PDF files", suffixes=(".pdf",))
    if len(paths) < 2:
        fail("Choose at least two PDFs to merge.")
    if v["order"] == "By file name":
        paths = sorted(paths, key=core.natural_key)
    out = output_file(v["out"], paths[0].with_name("merged.pdf"), ".pdf")
    counts = core.merge(paths, out, bookmarks=bool(v["bookmarks"]))
    rows, start = [], 1
    for i, (p, n) in enumerate(zip(paths, counts), 1):
        rows.append([i, p.name, n, f"{start}-{start + n - 1}" if n > 1 else str(start)])
        start += n
    from smallapps_win.images import size_text
    return Result(items=[("Pages in merged PDF", str(sum(counts))), ("Files merged", str(len(paths))),
                         ("Saved as", str(out)), ("File size", size_text(out.stat().st_size))],
                  columns=["#", "File", "Pages", "Pages in merged PDF"], rows=rows)


SPEC = {
    "slug": "pdf-merger",
    "name": "PDF Merger",
    "tagline": "Combine PDFs in any order",
    "button": "Merge",
    "inputs": [
        Input("files", "PDF files (in order, separated by ;)", "files", filetypes=PDF,
              help="Edit the list to change the order. Each file is added in full."),
        Input("order", "Order", "select", value="As listed", options=["As listed", "By file name"],
              help="By file name puts part2 before part10"),
        Input("bookmarks", "Add a bookmark for each file", "check", value=True),
        Input("out", "Save as (empty = merged.pdf next to the first file)", "savefile", filetypes=PDF),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
