"""Folder Size Analyzer — see which folders take the most disk space."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size


def compute(v: dict) -> Result:
    if not v["folder"].strip():
        fail("Choose a folder.")
    rows = core.analyze(Path(v["folder"].strip()))
    total = sum(r[1] for r in rows) or 1
    table = [[name, human_size(size), f"{size / total * 100:.1f}%", files] for name, size, files, _ in rows]
    biggest = rows[0][0] if rows else "—"
    return Result(items=[("Total size", human_size(sum(r[1] for r in rows))), ("Largest item", biggest),
                         ("Files", str(sum(r[2] for r in rows)))],
                  columns=["Folder", "Size", "Share", "Files"], rows=table)


SPEC = {
    "slug": "folder-size-analyzer",
    "name": "Folder Size Analyzer",
    "tagline": "See which folders take the most disk space",
    "button": "Analyze",
    "inputs": [Input("folder", "Folder or drive", "folder", value="", help="Example: C:\\Users\\you")],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
