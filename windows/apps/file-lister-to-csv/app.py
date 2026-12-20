"""File Lister to CSV — list files with size and dates to CSV."""
import core
from smallapps_win.files import need_folder, output_file
from smallapps_win.spec import Input, Result, human_size

CSV = [("CSV file", "*.csv")]
PREVIEW = 2000


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"])
    types = core.parse_types(v["types"])
    records, errors = core.collect(folder, bool(v["recursive"]), types)
    records = core.sort_records(records, v["sort"])
    out = output_file(v["out"], folder / "file list.csv", ".csv")
    core.write_csv(records, out)
    rows = [core.row(r) for r in records[:PREVIEW]]
    total = sum(r["size"] for r in records)
    notes = [f"Saved all {len(records):,} files to the CSV (open it in Excel)."]
    if len(records) > PREVIEW:
        notes.append(f"The table here shows the first {PREVIEW:,}.")
    if errors:
        notes.append(f"{errors} item(s) could not be read and are not in the list.")
    if records and all(r["ctime"] is None for r in records):
        notes.append("This system does not record when files were created, so that column is blank.")
    return Result(items=[("Files listed", f"{len(records):,}"), ("Total size", human_size(total)),
                         ("Saved as", str(out)), ("Folder", str(folder))],
                  columns=core.COLUMNS, rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "file-lister-to-csv",
    "name": "File Lister to CSV",
    "tagline": "List files with size and dates to CSV",
    "button": "List files",
    "inputs": [
        Input("folder", "Folder", "folder"),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("types", "Only these file types (optional)", help="Example: pdf, docx, jpg. Blank = all files"),
        Input("sort", "Sort by", "select", value=core.SORTS[0], options=core.SORTS),
        Input("out", "Save CSV as (empty = 'file list.csv' in the folder)", "savefile", filetypes=CSV),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
