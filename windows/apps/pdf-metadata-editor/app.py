"""PDF Metadata Editor — edit a PDF's title and author."""
import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    old = core.read_meta(src)
    if v["mode"] == "Only show current details":
        return Result(items=[(k.title(), old[k] or "(empty)") for k in core.FIELDS])
    out = output_file(v["out"], src.with_name(f"{src.stem} edited.pdf"), ".pdf")
    new = core.write_meta(src, out, {k: v[k] for k in core.FIELDS}, v["mode"] == "Change filled boxes only")
    return Result(columns=["Field", "Before", "After"],
                  rows=[[k.title(), old[k], new[k]] for k in core.FIELDS],
                  items=[("Saved as", str(out))])


SPEC = {
    "slug": "pdf-metadata-editor",
    "name": "PDF Metadata Editor",
    "tagline": "Edit title and author",
    "button": "Apply",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=[("PDF files", "*.pdf")]),
        Input("mode", "What to do", "select", value="Only show current details",
              options=["Only show current details", "Change filled boxes only", "Set exactly as typed (empty clears)"]),
        Input("title", "Title"),
        Input("author", "Author"),
        Input("subject", "Subject"),
        Input("keywords", "Keywords"),
        Input("out", "Save as (empty = '<name> edited.pdf')", "savefile", filetypes=[("PDF files", "*.pdf")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
