"""Filename Cleaner — remove illegal characters and spaces from names."""
import os

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail

ACTIONS = ["Preview", "Clean names", "Undo last clean"]


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"])
    if v["action"] not in ACTIONS:
        fail("Choose an action.")
    if v["action"] == ACTIONS[2]:
        n, failed = core.undo(folder)
        return Result(items=[("Files restored", str(n)), ("Could not restore", str(len(failed))),
                             ("Folder", str(folder))],
                      note="Old names are back and the log was removed." if not failed else "; ".join(failed))
    if v["spaces"] not in core.SPACES:
        fail("Choose what to do with spaces.")
    if v["level"] not in core.LEVELS:
        fail("Choose which characters to remove.")
    rows = core.plan(folder, bool(v["recursive"]), core.SPACES[v["spaces"]], v["level"] == core.LEVELS[1],
                     bool(v["ascii"]), bool(v["lower"]))
    table = [[os.path.relpath(p.parent, folder) if p.parent != folder else "", p.name, new] for p, new in rows]
    cols = ["Subfolder", "Old name", "New name"]
    if not rows:
        return Result(items=[("Files to rename", "0"), ("Folder", str(folder)), ("Log", "none")],
                      note="Every name is already clean. Nothing to do.")
    if v["action"] == ACTIONS[1]:
        n, failed = core.apply(folder, rows)
        note = f"Saved {core.LOG} in the folder so you can undo."
        if failed:
            note += " Could not rename: " + "; ".join(failed)
        return Result(items=[("Files renamed", str(n)), ("Could not rename", str(len(failed))),
                             ("Log", core.LOG)], columns=cols, rows=table, note=note)
    return Result(items=[("Files to rename", str(len(rows))), ("Folder", str(folder)), ("Log", "saved when you clean")],
                  columns=cols, rows=table,
                  note="Preview only, nothing changed. Names that would clash get _2, _3 added. "
                       "Only file names are cleaned, not folder names. Choose 'Clean names' to apply.")


def confirm(v: dict):
    if v["action"] == ACTIONS[1]:
        return "Rename the files as shown in the preview? A log is saved so you can undo."
    if v["action"] == ACTIONS[2]:
        return "Put back the names from the last clean in this folder?"
    return None


SPEC = {
    "slug": "filename-cleaner",
    "name": "Filename Cleaner",
    "tagline": "Remove illegal characters and spaces from names",
    "button": "Run",
    "inputs": [
        Input("folder", "Folder", "folder"),
        Input("spaces", "Replace spaces with", "select", value="Underscore (_)", options=list(core.SPACES)),
        Input("level", "Characters to remove", "select", value=core.LEVELS[0], options=core.LEVELS,
              help='Windows-illegal: < > : " / \\ | ? *. Web-unsafe adds # % & + = ! $ @ \' and similar.'),
        Input("ascii", "Plain English letters only (café -> cafe; drops Urdu and emoji)", "check", value=False),
        Input("lower", "Make names lowercase", "check", value=False),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("action", "Action", "select", value=ACTIONS[0], options=ACTIONS),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
