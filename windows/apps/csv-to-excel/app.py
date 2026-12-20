"""CSV to Excel — convert CSV files to real .xlsx workbooks, keeping leading zeros and long numbers."""
from pathlib import Path

import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    paths = split_paths(v["files"], "CSV files")
    core.check_files(paths)
    if v["delimiter"] not in core.DELIMITERS:
        fail("Choose the separator.")
    if v["encoding"] not in core.ENCODINGS:
        fail("Choose the text encoding.")
    opts = core.options(v["values"], v["date_order"], v["header"])
    out_text = (v["out"] or "").strip().strip('"')
    out_dir = Path(out_text) if out_text else None
    if out_dir is not None and not out_dir.is_dir():
        fail(f"Folder not found: {out_dir}")
    table, done, failed = core.convert(paths, out_dir, v["mode"], core.DELIMITERS[v["delimiter"]],
                                       core.ENCODINGS[v["encoding"]], opts)
    if not done:
        fail("No file was converted: " + " ".join(f"{r[0]}: {r[7]}" for r in table))
    note = ("Only plain numbers became numbers: leading zeros (phone numbers, codes), numbers with more than "
            "15 digits (CNIC, account numbers), codes like 1E5 and text starting with = are kept exactly as typed. "
            "The original CSV files were not changed.")
    return Result(items=[("Converted", f"{done:,} of {len(paths):,}"), ("Not converted", f"{failed:,}"),
                         ("Data rows", f"{sum(r[1] for r in table if isinstance(r[1], int)):,}"),
                         ("Saved in", str(out_dir) if out_dir else
                          str(paths[0].parent) if len({p.parent for p in paths}) == 1 else "next to each CSV")],
                  columns=["CSV file", "Data rows", "Columns", "Numbers", "Dates", "Saved as", "Separator", "Note"],
                  rows=table, note=note)


SPEC = {
    "slug": "csv-to-excel",
    "name": "CSV to Excel",
    "tagline": "Convert CSV files to XLSX",
    "button": "Convert",
    "inputs": [
        Input("files", "CSV files", "files", filetypes=core.CSV_TYPES, help="Pick one or many (.csv, .txt or .tsv)"),
        Input("mode", "Make", "select", value=core.EACH, options=core.MODES),
        Input("delimiter", "Separator", "select", value="Auto", options=list(core.DELIMITERS),
              help="Auto looks at the first line (comma, semicolon, tab or pipe)"),
        Input("encoding", "Text encoding", "select", value="Auto", options=list(core.ENCODINGS),
              help="Auto reads UTF-8 (with or without BOM) and falls back to Windows-1252"),
        Input("values", "Numbers and dates", "select", value=core.VALUES_ALL, options=core.VALUE_MODES),
        Input("date_order", "Dates in the CSV are written", "select", value=core.DAY_FIRST, options=core.DATE_ORDERS,
              help="2026-12-16 is always read as a date; 03/04/2026 follows this choice"),
        Input("header", "First row holds column names (bold, frozen, with filter buttons)", "check", value=True),
        Input("out", "Save into folder (empty = next to each CSV)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
