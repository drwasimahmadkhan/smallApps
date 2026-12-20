"""Encoding Converter — convert text files to UTF-8."""
from collections import Counter
from pathlib import Path

import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    action = v.get("action", core.ACTIONS[0])
    legacy = core.LEGACY.get(v.get("legacy"), "cp1252")
    bom = bool(v.get("bom"))
    files_value = (v.get("files") or "").strip()
    folder_value = (v.get("folder") or "").strip().strip('"')
    out_dir = None
    if action == core.ACTIONS[1]:
        out_value = (v.get("output") or "").strip().strip('"')
        if not out_value:
            fail("Choose the folder for the converted copies.")
        out_dir = Path(out_value)
    if files_value:
        paths = split_paths(files_value, "text files")
        root = paths[0].parent
        if out_dir is not None and len({p.parent for p in paths}) > 1:
            fail("The chosen files are in different folders. Pick files from one folder, or choose a folder.")
    elif folder_value:
        root = Path(folder_value)
        paths = core.collect(root, v.get("pattern", "*"), bool(v.get("subfolders")), skip=out_dir)
        if not paths:
            fail("No files in that folder match the pattern.")
    else:
        fail("Choose the text files, or a folder that holds them.")
    if out_dir is not None:
        if out_dir.resolve() == root.resolve():
            fail("Choose a different folder for the copies, or use 'Convert in place'.")
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            fail(f"Cannot create {out_dir} ({e.strerror or e}).")
    rows = core.plan(paths, legacy, bom)
    note = ""
    if action != core.ACTIONS[0]:
        done, failed = core.apply(rows, bom, root, out_dir)
        note = (f"Converted {done} file(s)" + (f" into {out_dir}." if out_dir else "; each original was kept as name.bak.")
                + (f" {failed} could not be written (see Status)." if failed else ""))
    else:
        todo = sum(r["action"] == "convert" for r in rows)
        note = (f"Preview only: {todo} file(s) would be converted. Check the 'First line' column reads correctly"
                " before converting; if it shows wrong letters, pick another code page.") if todo else "Nothing to convert."
    counts = Counter(r["label"] for r in rows if r["codec"])
    skipped = sum(r["action"].startswith(("skip", "failed")) for r in rows)
    table = [[str(r["path"].relative_to(root)) if r["path"].is_relative_to(root) else str(r["path"]),
              r["label"], r["sample"], r["action"]] for r in rows]
    return Result(items=[("Files checked", str(len(rows))),
                         ("Need converting" if action == core.ACTIONS[0] else "Converted",
                          str(sum(r["action"] in ("convert", "converted") for r in rows))),
                         ("Already UTF-8", str(sum(r["action"].startswith("already") for r in rows))),
                         ("Skipped or failed", str(skipped)),
                         ("Encodings found", ", ".join(f"{k} {n}" for k, n in counts.most_common()) or "—")],
                  columns=["File", "Encoding found", "First line", "Status"], rows=table, note=note)


def confirm(v: dict):
    if v.get("action") == core.ACTIONS[2]:
        return "Rewrite the files as UTF-8? Each original is kept next to it as name.bak."
    return None


SPEC = {
    "slug": "encoding-converter",
    "name": "Encoding Converter",
    "tagline": "Convert text files to UTF-8",
    "button": "Run",
    "inputs": [
        Input("files", "Text files", "files", help="Pick files, or leave blank and choose a folder below."),
        Input("folder", "Or files in a folder", "folder"),
        Input("pattern", "Only files matching (folder)", value="*.txt;*.csv;*.srt;*.html;*.xml;*.json;*.md;*.ini",
              help="Separate with ;"),
        Input("subfolders", "Include subfolders", "check", False),
        Input("legacy", "Files that are not UTF-8 are in", "select", list(core.LEGACY)[0], list(core.LEGACY),
              help="Old Urdu text files are usually Windows-1256. Preview shows the first line to check."),
        Input("bom", "Write a BOM (needed for Excel to open CSV files correctly)", "check", False),
        Input("action", "Action", "select", core.ACTIONS[0], core.ACTIONS),
        Input("output", "Folder for converted copies", "folder", help="Only for 'Save converted copies'."),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
