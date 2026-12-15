"""PDF Page Rotator — rotate selected PDF pages."""
import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result

ANGLES = {"90° clockwise": 90, "180°": 180, "90° anti-clockwise": 270}


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    out = output_file(v["out"], src.with_name(f"{src.stem} rotated.pdf"), ".pdf")
    n = core.rotate(src, out, v["pages"], ANGLES[v["angle"]])
    return Result(items=[("Pages rotated", str(n)), ("Saved as", str(out))])


SPEC = {
    "slug": "pdf-page-rotator",
    "name": "PDF Page Rotator",
    "tagline": "Rotate selected PDF pages",
    "button": "Rotate",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=[("PDF files", "*.pdf")]),
        Input("pages", "Pages (e.g. 1-3, 5 or all)", value="all"),
        Input("angle", "Rotate", "select", value="90° clockwise", options=list(ANGLES)),
        Input("out", "Save as (empty = '<name> rotated.pdf')", "savefile", filetypes=[("PDF files", "*.pdf")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
