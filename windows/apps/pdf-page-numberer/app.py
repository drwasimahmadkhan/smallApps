"""PDF Page Numberer — add page numbers to a PDF."""
import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    start = int(number(v["start"], "Start at", integer=True, minimum=0, maximum=100000))
    size = number(v["size"], "Text size", minimum=6, maximum=48)
    out = output_file(v["out"], src.with_name(f"{src.stem} numbered.pdf"), ".pdf")
    n, first, last = core.number_pages(src, out, v["format"], v["position"], start, size, bool(v["skip_first"]),
                                       v["pages"], v["prefix"].strip())
    return Result(items=[("Pages numbered", str(n)), ("Saved as", str(out)), ("First number", first),
                         ("Last number", last)],
                  note="The original PDF is not changed. Numbers count only the pages chosen, in page order.")


SPEC = {
    "slug": "pdf-page-numberer",
    "name": "PDF Page Numberer",
    "tagline": "Add page numbers to a PDF",
    "button": "Add numbers",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=[("PDF files", "*.pdf")]),
        Input("format", "Format", "select", value="Page 1 of N", options=core.FORMATS),
        Input("position", "Position", "select", value="Bottom centre", options=core.POSITIONS),
        Input("start", "Start at", value="1"),
        Input("size", "Text size (points)", value="11"),
        Input("skip_first", "Leave the first page (cover) without a number", "check", value=False),
        Input("pages", "Pages to number (e.g. all, 3-)", value="all"),
        Input("prefix", "Prefix (optional, e.g. a document code)"),
        Input("out", "Save as (empty = '<name> numbered.pdf')", "savefile", filetypes=[("PDF files", "*.pdf")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
