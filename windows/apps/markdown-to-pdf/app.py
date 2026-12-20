"""Markdown to PDF — Markdown notes typeset as a PDF with headings, lists, tables, code and bookmarks."""
import core
from smallapps_win.spec import Input

MD = [("Markdown", "*.md *.markdown *.mdown *.txt"), ("All files", "*.*")]


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "markdown-to-pdf",
    "name": "Markdown to PDF",
    "tagline": "Convert Markdown notes to PDF",
    "button": "Convert",
    "inputs": [
        Input("files", "Markdown files (separated by ;)", "files", filetypes=MD,
              help="Each file becomes its own PDF with the same name"),
        Input("page", "Page size", "select", value="A4", options=list(core.PAGES)),
        Input("size", "Text size (points)", "number", value="11", help="8 to 16; headings scale with it"),
        Input("odd", "Letters the PDF fonts do not have", "select", value=core.ODD[0], options=core.ODD,
              help="The built-in PDF fonts have Western letters only (no Urdu or emoji)"),
        Input("numbers", "Page numbers at the bottom", "check", value=True),
        Input("folder", "Save in folder", "folder", help="Empty = next to each Markdown file. Nothing is overwritten"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
