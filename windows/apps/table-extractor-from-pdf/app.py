"""Table Extractor from PDF — find tables in text PDFs (bank statements, price lists, reports) and save CSV."""
from pathlib import Path

import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result, fail

PDF = [("PDF files", "*.pdf")]
CSV = [("CSV for Excel", "*.csv")]


def compute(v: dict) -> Result:
    paths = split_paths(v.get("file", ""), "PDF file", suffixes=(".pdf",))
    if len(paths) != 1:
        fail("Choose one PDF at a time.")
    pdf = paths[0]
    gap, min_rows, layout = core.options(v)
    tables, read, empty = core.extract(pdf, v.get("pages", ""), v.get("password", ""), gap, min_rows)
    if not tables:
        fail(f"No tables found on the {read} page(s) read. Try 'Spaces between columns' = 2 and 'Fewest rows' = 2, "
             "or check that the table's columns are separated by space (not just lines).")
    base = output_file(v.get("out", ""), pdf.with_suffix(".csv"), ".csv")
    saved = core.save(tables, layout, base)
    rows = [[n, t.page, len(t.rows), t.cols, " | ".join(t.rows[0])[:120]] for n, t in enumerate(tables, 1)]
    note = ("Check the CSV against the PDF before relying on it: a cell that wraps onto two lines becomes two rows. "
            "Cells that look like Excel formulas are saved with a leading apostrophe.")
    if empty:
        note += f" {empty} page(s) had no text (scanned pictures) and were skipped."
    return Result(items=[("Tables found", str(len(tables))), ("Rows in all tables", str(sum(len(t.rows) for t in tables))),
                         ("Pages read", str(read)),
                         ("Saved as", str(saved[0]) if len(saved) == 1 else f"{len(saved)} CSV files in {saved[0].parent}")],
                  columns=["Table", "Page", "Rows", "Columns", "First row"], rows=rows, note=note)


SPEC = {
    "slug": "table-extractor-from-pdf",
    "name": "Table Extractor from PDF",
    "tagline": "Pull tables from text PDFs to CSV",
    "button": "Extract tables",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=PDF,
              help="A PDF with real text (made by a program or bank). Scanned PDFs need OCR first"),
        Input("pages", "Pages", value="all", help="all, or forms like 1-3, 5, 8-"),
        Input("password", "PDF password (only if it has one)", "password"),
        Input("gap", "Spaces between columns", "number", value=2,
              help="Text separated by at least this many spaces goes into separate columns"),
        Input("min_rows", "Fewest rows in a table", "number", value=3),
        Input("layout", "Save as", "select", value=core.ONE, options=core.LAYOUTS),
        Input("out", "CSV file (empty = same name as the PDF)", "savefile", filetypes=CSV),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
