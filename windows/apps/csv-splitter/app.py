"""CSV Splitter — split a big CSV into smaller files."""
from pathlib import Path

import core
from smallapps_win.files import unique_path
from smallapps_win.spec import Input, Result, fail, human_size, number

ENC_NAMES = {"utf-8-sig": "UTF-8 with BOM", "utf-16": "UTF-16 (saved as UTF-8 with BOM)",
             "utf-32": "UTF-32 (saved as UTF-8 with BOM)", "utf-8": "UTF-8",
             "cp1252": "Windows-1252 (ANSI)"}
DELIM_NAMES = {",": "comma", ";": "semicolon", "\t": "tab", "|": "pipe"}


def compute(v: dict) -> Result:
    src = (v.get("file") or "").strip().strip('"')
    if not src:
        fail("Choose the CSV file to split.")
    path = Path(src)
    if not path.is_file():
        fail(f"File not found: {path}")
    mode = v.get("mode", core.MODES[0])
    amount = 0
    if mode == core.MODES[0]:
        amount = number(v.get("amount"), "Rows per file", integer=True, minimum=1, maximum=core.MAX_ROWS_PER_FILE)
    elif mode == core.MODES[1]:
        amount = number(v.get("amount"), "Number of files", integer=True, minimum=2, maximum=core.MAX_PARTS)
    out_value = (v.get("output") or "").strip().strip('"')
    parent = Path(out_value) if out_value else path.parent
    if not parent.is_dir():
        fail(f"Folder not found: {parent}")
    out_dir = unique_path(parent / f"{path.stem} parts")
    res = core.split(path, out_dir, mode, amount, v.get("column", ""), bool(v.get("header", True)))
    rows = [[p.name, f"{n:,}", human_size(p.stat().st_size)] for p, n in res["parts"]]
    note = ("The column names are repeated at the top of every part." if res["header"] is not None
            else "The first row was treated as data.")
    if mode == core.MODES[1] and len(res["parts"]) < amount:
        note += f" Only {len(res['parts'])} files were needed for {res['rows']:,} rows."
    return Result(items=[("Files made", str(len(res["parts"]))), ("Data rows", f"{res['rows']:,}"),
                         ("Read as", f"{ENC_NAMES[res['encoding']]}, {DELIM_NAMES[res['delimiter']]}-separated"),
                         ("Saved in", str(out_dir))],
                  columns=["File", "Data rows", "Size"], rows=rows, note=note)


SPEC = {
    "slug": "csv-splitter",
    "name": "CSV Splitter",
    "tagline": "Split a big CSV into smaller files",
    "button": "Split",
    "inputs": [
        Input("file", "CSV file", "file", filetypes=[("CSV files", "*.csv *.txt *.tsv"), ("All files", "*.*")]),
        Input("mode", "Split by", "select", core.MODES[0], core.MODES),
        Input("amount", "Rows per file / number of files", value="1000",
              help="Used by the first two choices. 10 rows into 4 files gives 3 + 3 + 2 + 2. Excel opens at most 1,048,575 data rows."),
        Input("column", "Column to split by", help="Name or number, for 'One file per value'. Example: City"),
        Input("header", "First row has the column names", "check", True),
        Input("output", "Save parts in (optional)", "folder",
              help="A new '<name> parts' folder is made here. Default: next to the CSV. Nothing is overwritten."),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
