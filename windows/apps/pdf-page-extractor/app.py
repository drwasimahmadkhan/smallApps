"""PDF Page Extractor — save chosen pages as a new PDF."""
import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    if not v["pages"].strip():
        fail("Enter the pages to keep, e.g. 1-3, 7.")
    out = output_file(v["out"], src.with_name(f"{src.stem} pages.pdf"), ".pdf")
    idx = core.extract(src, out, v["pages"])
    return Result(items=[("Pages saved", str(len(idx))), ("Saved as", str(out))])


SPEC = {
    "slug": "pdf-page-extractor",
    "name": "PDF Page Extractor",
    "tagline": "Save chosen pages as a new PDF",
    "button": "Extract",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=[("PDF files", "*.pdf")]),
        Input("pages", "Pages to keep, in order (e.g. 3, 1-2, 9-)", value="1"),
        Input("out", "Save as (empty = '<name> pages.pdf')", "savefile", filetypes=[("PDF files", "*.pdf")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
