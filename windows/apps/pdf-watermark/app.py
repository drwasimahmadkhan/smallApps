"""PDF Watermark — stamp text on every page."""
import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.pdf import is_encrypted
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    size = number(v["size"], "Text size", minimum=6, maximum=300)
    opacity = number(v["opacity"], "Opacity", minimum=5, maximum=100) / 100
    out = output_file(v["out"], src.with_name(f"{src.stem} watermarked.pdf"), ".pdf")
    protected = is_encrypted(src)   # here only a PDF with print/copy limits and no open password gets through
    n = core.watermark(src, out, v["text"], v["position"], size, opacity, v["pages"])
    note = "The watermark is added on top of each page. The original file is unchanged."
    if protected:
        note += (" The original had permission limits (such as no printing or copying); the watermarked copy does "
                 "not keep them, so protect it again (PDF Password Protect) if it needs them.")
    return Result(items=[("Pages stamped", str(n)), ("Saved as", str(out)), ("Text", v["text"].strip())], note=note)


SPEC = {
    "slug": "pdf-watermark",
    "name": "PDF Watermark",
    "tagline": "Stamp text on every page",
    "button": "Add watermark",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=[("PDF files", "*.pdf")]),
        Input("text", "Watermark text", value="CONFIDENTIAL"),
        Input("position", "Position", "select", value=core.POSITIONS[0], options=core.POSITIONS),
        Input("size", "Text size (points)", value="60"),
        Input("opacity", "Opacity %", value="25"),
        Input("pages", "Pages (e.g. all, 1-3, 5)", value="all"),
        Input("out", "Save as (empty = '<name> watermarked.pdf')", "savefile", filetypes=[("PDF files", "*.pdf")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
