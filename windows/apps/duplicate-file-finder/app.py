"""Duplicate File Finder — find duplicate files by content hash and free space."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size, number


def compute(v: dict) -> Result:
    folders = [Path(p.strip().strip('"')) for p in (v["folders"] or "").split(";") if p.strip().strip('"')]
    if not folders:
        fail("Choose at least one folder.")
    min_kb = number(v["min_kb"], "Ignore files smaller than (KB)", minimum=0, maximum=100 * 1024 * 1024)
    # The duplicates folder is always left out of the scan, so copies moved there earlier are not
    # reported again as duplicates of the files they were taken from.
    target = Path((v["target"] or "").strip().strip('"') or str(folders[0] / "_duplicates"))
    groups = core.find_duplicates(folders, max(1, int(min_kb * 1024)), skip=target)
    sizes = [_size(g[0]) for g in groups]
    wasted = sum(s * (len(g) - 1) for s, g in zip(sizes, groups))
    rows = []
    for gi, (g, size) in enumerate(zip(groups, sizes), 1):
        for j, p in enumerate(g):
            rows.append([gi, "keep" if j == 0 else "duplicate", human_size(size), str(p)])
    items = [("Space you can free", human_size(wasted)), ("Duplicate groups", str(len(groups))),
             ("Extra copies", str(sum(len(g) - 1 for g in groups)))]
    note = "Nothing was changed." if groups else "No duplicate files found."
    if v["move"] and groups:
        n, bad = core.move_extras(groups, target)
        note = (f"Moved {n} extra copies to {target} (see {core.LOG} there for where each came from). "
                "Review them, then delete if you are sure.")
        if bad:
            note += f" {bad} file(s) could not be moved (in use or read-only)."
    return Result(items=items, columns=["Group", "Action", "Size", "Path"], rows=rows, note=note)


def _size(p: Path) -> int:
    try:
        return p.stat().st_size
    except OSError:
        return 0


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
