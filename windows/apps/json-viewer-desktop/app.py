"""JSON Viewer (desktop) — tree view for large JSON files."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size, number


def compute(v: dict) -> Result:
    name = (v["file"] or "").strip().strip('"')
    if not name:
        fail("Choose a JSON file.")
    depth = number(v["depth"], "Levels to show", integer=True, minimum=0, maximum=50)
    max_rows = number(v["max_rows"], "Most rows to list", integer=True, minimum=1, maximum=5000)
    path = Path(name)
    doc = core.load(path)
    node, parts = core.resolve(doc.data, core.parse_path(v["start"]))
    find = (v["find"] or "").strip()
    if len(find) > 200:
        fail("The search text is too long (at most 200 characters).")
    count, deepest = core.stats(doc.data)
    notes = []
    if find:
        rows, hits = core.search(node, parts, find, max_rows)
        shown = f"{hits:,} match{'es' if hits != 1 else ''}"
        if hits > len(rows):
            notes.append(f"Only the first {len(rows):,} matches are listed.")
        if not hits:
            notes.append(f'Nothing under {core.fmt_path(parts)} has a key or value containing "{find}".')
    else:
        rows, cut = core.tree(node, parts, depth, max_rows)
        shown = f"{len(rows):,} row{'s' if len(rows) != 1 else ''}"
        if cut:
            notes.append(f"Only the first {len(rows):,} rows are listed. Lower the levels or open a branch with "
                         "'Start at path' (copy a path from the first column).")
    if doc.lines:
        notes.append("The file is JSON Lines (one value per line), shown as an array: line 1 is [0].")
    if doc.duplicates:
        notes.append(f"{doc.duplicates} key(s) appear twice in the same object; only the last value of each is shown.")
    if doc.nonstandard:
        notes.append(f"{doc.nonstandard} NaN/Infinity value(s) found: these are not standard JSON and many tools reject them.")
    if doc.encoding.startswith("Windows"):
        notes.append("The file is not UTF-8, so it was read as Windows-1252; some letters may look wrong.")
    return Result(items=[("Showing", shown), ("Values in the file", f"{count:,}"),
                         ("Deepest nesting", f"{deepest} level{'s' if deepest != 1 else ''}"),
                         ("Top level", core.preview(doc.data)), ("File size", human_size(path.stat().st_size))],
                  columns=["Path", "Key", "Type", "Value"], rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "json-viewer-desktop",
    "name": "JSON Viewer (desktop)",
    "tagline": "Tree view for large JSON files",
    "button": "Open",
    "inputs": [
        Input("file", "JSON file", "file", filetypes=[("JSON", "*.json;*.jsonl;*.ndjson;*.geojson"), ("All files", "*.*")],
              help=f"Up to {core.MAX_MB} MB. JSON Lines (one value per line) also works."),
        Input("start", "Start at path (optional)", value="",
              help="Open one branch, e.g. items[0].address. Copy paths from the first column. Blank = the whole file."),
        Input("depth", "Levels to show", value="2", help="0 = only the starting value, 1 = its children, and so on"),
        Input("find", "Find keys or values containing (optional)", value="",
              help="Searches every level under the start, any case"),
        Input("max_rows", "Most rows to list", value="2000"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
