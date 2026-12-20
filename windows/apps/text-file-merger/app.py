"""Text File Merger — merge many text files into one."""
from pathlib import Path

import core
from smallapps_win.files import split_paths, unique_path
from smallapps_win.spec import Input, Result, fail, human_size


def compute(v: dict) -> Result:
    files_value = (v.get("files") or "").strip()
    folder_value = (v.get("folder") or "").strip().strip('"')
    out_value = (v.get("output") or "").strip().strip('"')
    if files_value:
        paths = split_paths(files_value, "text files")
        root, default_out = None, paths[0].parent / "merged.txt"
    elif folder_value:
        root = Path(folder_value)
        if not root.is_dir():
            fail(f"Folder not found: {root}")
        default_out = root.parent / f"{root.name or 'folder'} merged.txt"
        paths = None
    else:
        fail("Choose the text files, or a folder that holds them.")
    out = Path(out_value) if out_value else default_out
    if not out.suffix:
        out = out.with_name(out.name + ".txt")
    if not out.parent.is_dir():
        fail(f"Folder not found: {out.parent}")
    if paths is None:
        paths = core.collect(root, v.get("pattern", "*.txt"), bool(v.get("subfolders")), exclude=out)
        if not paths:
            fail("No files in that folder match the pattern.")
    else:
        paths = [p for p in paths if p.resolve() != out.resolve()]
    paths = core.order(paths, v.get("order", core.ORDERS[0]), root)
    out = unique_path(out)
    names = {p: str(p.relative_to(root)) for p in paths} if root else None
    rows = core.merge(paths, out, v.get("separator", core.SEPARATORS[0]), core.EOLS.get(v.get("eol"), "\r\n"),
                      bool(v.get("bom")), names)
    merged = [r for r in rows if r[4].startswith("merged")]
    skipped = len(rows) - len(merged)
    note = f"{skipped} file(s) were skipped (see Status)." if skipped else ""
    return Result(items=[("Files merged", f"{len(merged)} of {len(rows)}"),
                         ("Total lines", f"{sum(r[3] for r in merged):,}"),
                         ("Merged file size", human_size(out.stat().st_size)),
                         ("Saved as", str(out))],
                  columns=["#", "File", "Encoding read", "Lines", "Status"], rows=rows, note=note)


SPEC = {
    "slug": "text-file-merger",
    "name": "Text File Merger",
    "tagline": "Merge many text files into one",
    "button": "Merge",
    "inputs": [
        Input("files", "Text files", "files", filetypes=[("Text files", "*.txt *.log *.csv *.md"), ("All files", "*.*")],
              help="Pick files, or leave blank and choose a folder below."),
        Input("folder", "Or every file in a folder", "folder"),
        Input("pattern", "Only files matching (folder)", value="*.txt", help="Example: *.txt;*.log"),
        Input("subfolders", "Include subfolders", "check", False),
        Input("order", "Order", "select", core.ORDERS[0], core.ORDERS),
        Input("separator", "Between files", "select", core.SEPARATORS[0], core.SEPARATORS),
        Input("eol", "Line endings", "select", "Windows (CRLF)", list(core.EOLS)),
        Input("bom", "Add a UTF-8 BOM (for old Notepad and Excel)", "check", False),
        Input("output", "Save merged file as (optional)", "savefile", filetypes=[("Text file", "*.txt")],
              help="Default: 'merged.txt' next to the files, or '<folder> merged.txt' beside the folder. Never overwrites."),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
