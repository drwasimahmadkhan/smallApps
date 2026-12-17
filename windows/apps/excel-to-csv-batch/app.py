"""Excel to CSV (batch) — export the sheets of many .xlsx workbooks to CSV files at once."""
from pathlib import Path

import core
from smallapps_win.files import unique_path
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    opts = core.options(v["which"], v["names"], v["encoding"], v["delimiter"], v["date_style"], v["guard"])
    out_text = (v["out"] or "").strip().strip('"')
    out_dir = Path(out_text) if out_text else None
    if out_dir is not None and not out_dir.is_dir():
        fail(f"Folder not found: {out_dir}")
    books, problems, walk = core.find_books(v["files"], v["folder"], bool(v["recursive"]), out_dir)
    if not books:
        fail("Nothing to export: " + " ".join(f"{r[0]}: {r[5]}" for r in problems))
    if out_dir is None:
        out_dir = unique_path(books[0].parent / core.OUT_NAME)
        out_dir.mkdir(parents=True, exist_ok=True)
    table, written, bad = core.export_all(books, out_dir, opts, bool(v["hidden"]))
    table = problems + table
    notes = ["Numbers are written as stored (no thousands commas; 15% is 0.15). Dates and times follow the "
             "chosen style. Formulas give their last calculated result. The workbooks were not changed."]
    if walk.links:
        notes.append(f"{walk.links} linked folder(s) or shortcut(s) were not followed.")
    if walk.unreadable:
        notes.append(f"{walk.unreadable} place(s) could not be read.")
    return Result(items=[("CSV files written", f"{written:,}"), ("Workbooks read", f"{len(books):,}"),
                         ("Problems", f"{bad + len(problems):,}"), ("Saved in", str(out_dir))],
                  columns=["Workbook", "Sheet", "Rows", "Columns", "Saved as", "Note"], rows=table,
                  note=" ".join(notes))


SPEC = {
    "slug": "excel-to-csv-batch",
    "name": "Excel to CSV (batch)",
    "tagline": "Export sheets to CSV",
    "button": "Export",
    "inputs": [
        Input("files", "Excel workbooks", "files", filetypes=core.EXCEL_TYPES, help=".xlsx or .xlsm; pick one or many"),
        Input("folder", "Or a folder of workbooks", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("which", "Sheets to export", "select", value=core.ALL, options=core.WHICH),
        Input("names", "Sheet names (for 'Only the sheets named below')", help="Separated by commas, e.g. Sales, Stock"),
        Input("hidden", "Also export hidden sheets", "check", value=False),
        Input("encoding", "Text encoding", "select", value=list(core.ENCODINGS)[0], options=list(core.ENCODINGS)),
        Input("delimiter", "Separator", "select", value="Comma (,)", options=list(core.DELIMITERS),
              help="Semicolon suits Excel set to a European language"),
        Input("date_style", "Write dates as", "select", value="16-12-2026", options=list(core.DATE_STYLES)),
        Input("guard", "Put ' before text starting with = + - @ (safe to open in Excel)", "check", value=True,
              help="Turn off when the CSV goes into another program that needs the exact text"),
        Input("out", "Save into folder (empty = a new 'CSV export' folder next to the first workbook)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
