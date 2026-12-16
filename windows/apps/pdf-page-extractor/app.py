"""PDF Page Extractor — save chosen pages as a new PDF."""
import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    mode = v.get("mode") or core.MODES[0]
    if mode not in core.MODES:
        fail("Choose whether to keep or remove the pages.")
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    if not (v["pages"] or "").strip():
        fail("Enter the pages, e.g. 1-3, 7.")
    suffix = "pages" if mode == core.MODES[0] else "trimmed"
    out = output_file(v["out"], src.with_name(f"{src.stem} {suffix}.pdf"), ".pdf")
    idx, total = core.extract(src, out, v["pages"], mode)
    order = ", ".join(str(i + 1) for i in idx[:30]) + (" …" if len(idx) > 30 else "")
    return Result(items=[("Pages saved", f"{len(idx)} of {total}"), ("Original pages in the new file", order),
                         ("Saved as", str(out))])


SPEC = {
    "slug": "pdf-page-extractor",
    "name": "PDF Page Extractor",
    "tagline": "Save chosen pages as a new PDF",
    "button": "Extract",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=[("PDF files", "*.pdf")]),
        Input("pages", "Pages (e.g. 3, 1-2, 9-)", value="1", help="'9-' means page 9 to the end"),
        Input("mode", "What to do", "select", value=core.MODES[0], options=core.MODES),
        Input("out", "Save as (empty = '<name> pages.pdf')", "savefile", filetypes=[("PDF files", "*.pdf")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
