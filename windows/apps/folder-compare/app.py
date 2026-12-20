"""Folder Compare — compare two folders and show differences."""
from datetime import datetime

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail, human_size

MODES = ["Size and date (fast)", "Content (reads every matching file)"]
SHOW = ["Only differences", "Everything"]


def _date(t):
    return datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M") if t is not None else ""


def _size(n):
    return human_size(n) if n is not None else ""


def compute(v: dict) -> Result:
    a = need_folder(v["a"], "folder A")
    b = need_folder(v["b"], "folder B")
    if v["mode"] not in MODES:
        fail("Choose how to compare the files.")
    show = v.get("show") or SHOW[0]
    if show not in SHOW:
        fail("Choose what to show.")
    res = core.compare(a, b, by_content=v["mode"] == MODES[1], recursive=bool(v["recursive"]))
    c = res["counts"]
    rows = [[st, rel, detail, _size(sa), _size(sb), _date(ta), _date(tb)]
            for st, rel, detail, sa, sb, ta, tb in res["rows"] if show == SHOW[1] or st != core.SAME]
    differences = c[core.DIFFERENT] + c[core.ONLY_A] + c[core.ONLY_B] + c[core.FOLDER_ONLY_A] + c[core.FOLDER_ONLY_B]
    items = [("Differences", str(differences)),
             ("Same", str(c[core.SAME])),
             ("Changed (in both, not the same)", str(c[core.DIFFERENT])),
             ("Only in A", f"{c[core.ONLY_A]} file(s), {c[core.FOLDER_ONLY_A]} folder(s)"),
             ("Only in B", f"{c[core.ONLY_B]} file(s), {c[core.FOLDER_ONLY_B]} folder(s)")]
    notes = []
    if not differences and not c[core.UNREADABLE]:
        notes.append("The folders match." if c[core.SAME] else "Both folders are empty.")
    if c[core.UNREADABLE]:
        notes.append(f"{c[core.UNREADABLE]} file pair(s) could not be read (in use or no permission).")
    if res["errors"]:
        notes.append(f"{res['errors']} item(s) could not be opened and were left out.")
    if v["mode"] == MODES[0]:
        notes.append("Same size and modified time (within 2 seconds) counts as the same. "
                     "Choose 'Content' to check the bytes.")
    notes.append("Nothing was changed.")
    return Result(items=items, columns=["Status", "Path", "Detail", "Size in A", "Size in B", "Modified in A",
                                        "Modified in B"], rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "folder-compare",
    "name": "Folder Compare",
    "tagline": "Compare two folders and show differences",
    "button": "Compare",
    "inputs": [
        Input("a", "Folder A", "folder", help="For example your working folder"),
        Input("b", "Folder B", "folder", help="For example its backup on a USB drive"),
        Input("mode", "Compare files by", "select", value=MODES[0], options=MODES),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("show", "Show", "select", value=SHOW[0], options=SHOW),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
