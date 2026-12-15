"""Duplicate File Finder — find duplicate files by content hash and free space."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size, number


def compute(v: dict) -> Result:
    folders = [Path(p.strip()) for p in v["folders"].split(";") if p.strip()]
    if not folders:
        fail("Choose at least one folder.")
    min_kb = number(v["min_kb"], "Minimum size (KB)", minimum=0)
    groups = core.find_duplicates(folders, max(1, int(min_kb * 1024)))
    wasted = sum(g[0].stat().st_size * (len(g) - 1) for g in groups)
    rows = []
    for gi, g in enumerate(groups, 1):
        for j, p in enumerate(g):
            rows.append([gi, "keep" if j == 0 else "duplicate", human_size(p.stat().st_size), str(p)])
    items = [("Space you can free", human_size(wasted)), ("Duplicate groups", str(len(groups))),
             ("Extra copies", str(sum(len(g) - 1 for g in groups)))]
    note = "Nothing was changed."
    if v["move"] and groups:
        target = Path(v["target"].strip() or str(folders[0] / "_duplicates"))
        n = core.move_extras(groups, target)
        note = f"Moved {n} extra copies to {target}. Review them, then delete if you are sure."
    return Result(items=items, columns=["Group", "Action", "Size", "Path"], rows=rows, note=note)


def confirm(v: dict):
    if v["move"]:
        return "Move every extra copy into the duplicates folder? The first copy of each file stays where it is."
    return None


SPEC = {
    "slug": "duplicate-file-finder",
    "name": "Duplicate File Finder",
    "tagline": "Find duplicate files by content hash and free space",
    "button": "Scan",
    "inputs": [
        Input("folders", "Folders to scan", "folder", help="Separate several folders with ;"),
        Input("min_kb", "Ignore files smaller than (KB)", value="1"),
        Input("move", "Move extra copies to a duplicates folder", "check", False),
        Input("target", "Duplicates folder (optional)", "folder", help="Default: _duplicates inside the first folder"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
