"""Folder Size Analyzer — see which folders take the most disk space."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size, number


def compute(v: dict) -> Result:
    folder = (v["folder"] or "").strip().strip('"')
    if not folder:
        fail("Choose a folder.")
    limit = number(v.get("limit", "50"), "Rows to show", integer=True, minimum=1, maximum=100000)
    rows, skipped = core.analyze(Path(folder))
    total_bytes = sum(r[1] for r in rows)
    total = total_bytes or 1
    shown = core.order(rows, v.get("sort", "Size"))[:limit]
    table = [[name + ("\\" if is_dir else ""), human_size(size), f"{size / total * 100:.1f}%", files]
             for name, size, files, is_dir in shown]
    rest = rows and len(rows) - len(shown)
    if rest:
        others = [r for r in rows if r not in shown]
        table.append([f"({rest} more)", human_size(sum(r[1] for r in others)),
                      f"{sum(r[1] for r in others) / total * 100:.1f}%", sum(r[2] for r in others)])
    biggest = rows[0] if rows else None
    items = [("Total size", human_size(total_bytes)),
             ("Largest item", f"{biggest[0]} ({human_size(biggest[1])})" if biggest else "—"),
             ("Files", f"{sum(r[2] for r in rows):,}"),
             ("Subfolders", str(sum(1 for r in rows if r[3])))]
    note = "The folder is empty." if not rows else ""
    if skipped:
        note = f"{skipped} item(s) could not be read (no permission) and are not counted."
    return Result(items=items, columns=["Folder", "Size", "Share", "Files"], rows=table, note=note)


SPEC = {
    "slug": "folder-size-analyzer",
    "name": "Folder Size Analyzer",
    "tagline": "See which folders take the most disk space",
    "button": "Analyze",
    "inputs": [
        Input("folder", "Folder or drive", "folder", value="", help="Example: C:\\Users\\you"),
        Input("sort", "Sort by", "select", "Size", ["Size", "File count", "Name"]),
        Input("limit", "Rows to show", value="50", help="The rest are added up in one line"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
