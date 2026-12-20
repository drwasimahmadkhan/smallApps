"""Hidden Files Viewer — list hidden and system files."""
from datetime import datetime

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, human_size


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"], "folder or drive")
    res = core.scan(folder, v.get("show") or core.SHOW[0], bool(v["recursive"]))
    rows = res["rows"]
    table = [[rel, kind, flags, human_size(size) if kind != "Link" else "", files if kind == "Folder" else "",
              datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M"), note]
             for rel, kind, flags, size, files, mtime, note in rows]
    files = sum(1 for r in rows if r[1] == "File")
    dirs = sum(1 for r in rows if r[1] == "Folder")
    links = sum(1 for r in rows if r[1] == "Link")
    system = sum(1 for r in rows if "System" in r[2])
    virus = sum(1 for r in rows if r[6] == core.SHORTCUT_VIRUS)
    items = [("Items found", f"{len(rows):,}"),
             ("Files / folders / links", f"{files:,} / {dirs:,} / {links:,}"),
             ("Marked as system", f"{system:,}"),
             ("Space used by hidden files", human_size(res["hidden_bytes"]))]
    if virus:
        items.append(("Possible shortcut-virus folders", str(virus)))
    notes = []
    if not rows:
        notes.append("No hidden or system items found here.")
    if res["truncated"]:
        notes.append(f"Only the first {core.MAX_ROWS:,} items are listed.")
    if res["errors"]:
        notes.append(f"{res['errors']} item(s) could not be read (no permission or in use).")
    notes.append("A folder's size includes everything inside it. Links and junctions are listed but not "
                 "opened. Nothing was changed; use File Attribute Manager to unhide items.")
    return Result(items=items, columns=["Path", "Kind", "Flags", "Size", "Files inside", "Modified", "What it is"],
                  rows=table, note=" ".join(notes))


SPEC = {
    "slug": "hidden-files-viewer",
    "name": "Hidden Files Viewer",
    "tagline": "List hidden and system files",
    "button": "List",
    "inputs": [
        Input("folder", "Folder or drive", "folder", help="For example a USB drive such as E:\\"),
        Input("show", "Show", "select", value=core.SHOW[0], options=core.SHOW),
        Input("recursive", "Include subfolders", "check", value=True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
