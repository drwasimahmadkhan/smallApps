"""CSV Merger — combine CSV files with the same columns."""
import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result, fail

CSV = [("CSV files", "*.csv *.txt *.tsv"), ("All files", "*.*")]


def compute(v: dict) -> Result:
    paths = split_paths(v["files"], "CSV files")
    if len(paths) < 2:
        fail("Choose at least two CSV files to merge.")
    if len(paths) > 500:
        fail("Choose at most 500 files at a time.")
    keys = [str(p.resolve()).casefold() for p in paths]
    if len(set(keys)) != len(keys):
        fail("The same file is chosen twice.")
    res = core.merge(paths, v["mode"], bool(v["source"]), bool(v["dedupe"]))
    out = output_file(v["out"], paths[0].with_name("merged.csv"), ".csv")
    core.write_csv(res["header"], res["rows"], out)
    rows = [[name, read, kept, delim, enc] for name, read, kept, delim, enc in res["per_file"]]
    notes = []
    if res["duplicates"]:
        notes.append(f"{res['duplicates']} duplicate row(s) left out.")
    if res["repeated_headers"]:
        notes.append(f"{res['repeated_headers']} repeated header line(s) inside the files left out.")
    notes.append("Saved as comma-separated UTF-8, which Excel opens directly. The original files were not changed.")
    return Result(items=[("Rows written", f"{len(res['rows']):,}"), ("Files merged", str(len(paths))),
                         ("Columns", str(len(res["header"]))), ("Saved as", str(out))],
                  columns=["File", "Rows read", "Rows kept", "Delimiter", "Encoding"], rows=rows,
                  note=" ".join(notes))


SPEC = {
    "slug": "csv-merger",
    "name": "CSV Merger",
    "tagline": "Combine CSV files with the same columns",
    "button": "Merge",
    "inputs": [
        Input("files", "CSV files (in order, separated by ;)", "files", filetypes=CSV,
              help="Comma, semicolon and tab files all work; the first file sets the column order"),
        Input("mode", "Columns", "select", value=core.MODES[0], options=core.MODES),
        Input("source", "Add the source file name as a column", "check", value=False),
        Input("dedupe", "Leave out duplicate rows", "check", value=False),
        Input("out", "Save as (empty = merged.csv next to the first file)", "savefile", filetypes=CSV),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
