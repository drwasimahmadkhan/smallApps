"""CSV Editor — edit CSV files in a grid."""
import os
from pathlib import Path

import core
from smallapps_win.files import unique_path
from smallapps_win.spec import Input, Result, fail, number

DELIMS = {"Auto": None, "Comma ,": ",", "Semicolon ;": ";", "Tab": "\t", "Pipe |": "|"}
ENC_NAME = {"utf-8-sig": "UTF-8 with BOM (Excel)", "utf-8": "UTF-8", "utf-16": "UTF-16", "cp1252": "Windows-1252 (ANSI)"}


def compute(v: dict) -> Result:
    name = (v["file"] or "").strip().strip('"')
    if not name:
        fail("Choose a CSV file.")
    if v["delimiter"] not in DELIMS:
        fail("Choose the separator.")
    show = number(v["show"], "Rows to show", integer=True, minimum=1, maximum=5000)
    src = Path(name)
    t = core.load(src, DELIMS[v["delimiter"]], bool(v["header"]))
    changes = core.apply(t, v["commands"])
    notes = []
    if t.padded:
        notes.append(f"{t.padded} short row(s) were padded with empty cells to {len(t.header)} columns.")
    saved = "Not saved (preview only)"
    out_name = (v["save_to"] or "").strip().strip('"')
    if out_name:
        out = Path(out_name)
        if not out.suffix:
            out = out.with_suffix(src.suffix or ".csv")
        if not out.parent.is_dir():
            fail(f"Folder not found: {out.parent}")
        same = out.exists() and os.path.normcase(str(out.resolve())) == os.path.normcase(str(src.resolve()))
        if same and not v["overwrite"]:
            fail("To save over the original file, tick 'Replace the original file'. Or choose another name.")
        if same:
            bak = core.backup(src)
            notes.append(f"The original was kept as {bak.name}.")
        elif out.exists():
            out = unique_path(out)
            notes.append(f"A file with that name exists, so this was saved as {out.name}.")
        enc = core.write(t, out)
        saved = str(out)
        if enc != t.encoding:
            notes.append("Some letters do not exist in Windows-1252, so the file was saved as UTF-8 (Excel opens it).")
    elif changes:
        notes.append("Choose 'Save to' to write these changes; nothing has been changed on disk.")
    if changes:
        notes.append("Changes: " + "; ".join(changes[:20]) + (" …" if len(changes) > 20 else ""))
    rows = [[i] + r for i, r in enumerate(t.rows[:show], 1)]
    if len(t.rows) > show:
        notes.append(f"Showing the first {show:,} of {len(t.rows):,} rows.")
    sep = {",": "comma", ";": "semicolon", "\t": "tab", "|": "pipe"}[t.delimiter]
    return Result(items=[("Rows", f"{len(t.rows):,}"), ("Columns", str(len(t.header))), ("Changes made", str(len(changes))),
                         ("Format", f"{ENC_NAME[t.encoding]}, {sep}-separated"), ("Saved to", saved)],
                  columns=["#"] + core.display_names(t.header), rows=rows, note=" ".join(notes))


def confirm(v: dict):
    if v["overwrite"] and (v["save_to"] or "").strip():
        return "Save the changes over the original file? A .bak copy of it is kept next to it."
    return None


SPEC = {
    "slug": "csv-editor",
    "name": "CSV Editor",
    "tagline": "Edit CSV files in a grid",
    "button": "Apply",
    "inputs": [
        Input("file", "CSV file", "file", filetypes=[("CSV", "*.csv;*.tsv;*.txt"), ("All files", "*.*")],
              help="Opens with no edits first: the grid on the right shows row numbers to use below"),
        Input("delimiter", "Separator", "select", "Auto", options=list(DELIMS)),
        Input("header", "First row is column names", "check", True),
        Input("commands", "Edits (one per line, run in order)", "multiline", value="",
              help="set 3 Price = 250 | add row Ali, 0300-1234567 | delete rows 2-5 | delete rows where City = Quetta "
                   "| add column Status = new | rename column Qty to Quantity | sort by Price desc | "
                   "replace \"Lhr\" with \"Lahore\" in City"),
        Input("show", "Rows to show", value="1000"),
        Input("save_to", "Save to (optional)", "savefile", filetypes=[("CSV", "*.csv")],
              help="Blank = preview only. Leading zeros like 0300 are kept exactly."),
        Input("overwrite", "Replace the original file (keeps a .bak copy)", "check", False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
