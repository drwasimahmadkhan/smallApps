"""File Extension Changer — change extensions in bulk."""
import os

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail

ACTIONS = ["Preview", "Change extensions", "Undo last change"]


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"])
    action = v["action"]
    if action not in ACTIONS:
        fail("Choose an action.")
    if action == ACTIONS[2]:
        n, failed = core.undo(folder)
        note = "Names restored and the log removed." if not failed else "Some files could not be restored: " + "; ".join(failed)
        return Result(items=[("Files restored", str(n)), ("Could not restore", str(len(failed))),
                             ("Folder", str(folder))], note=note)
    rows = core.plan(folder, v["from_ext"], v["to_ext"], bool(v["recursive"]))
    if not rows:
        fail("No files with those extensions in this folder.")
    todo = [r for r in rows if not r[2]]
    skipped = [r for r in rows if r[2] and r[2] != "unchanged"]
    table = [[os.path.relpath(p.parent, folder) if p.parent != folder else "", p.name, nn, prob or "ok"]
             for p, nn, prob in rows]
    cols = ["Subfolder", "Old name", "New name", "Status"]
    note = ("Changing an extension only renames the file; it does not convert it. "
            "A .docx renamed to .pdf will not open as a PDF.")
    if action == ACTIONS[1]:
        n, failed = core.apply(folder, rows)
        extra = f" Could not rename: {'; '.join(failed)}." if failed else ""
        return Result(items=[("Files renamed", str(n)), ("Skipped", str(len(skipped) + len(failed))),
                             ("Files matched", str(len(rows)))], columns=cols, rows=table,
                      note=f"Saved {core.LOG} in the folder so you can undo.{extra} {note}")
    return Result(items=[("Files to rename", str(len(todo))), ("Skipped", str(len(skipped))),
                         ("Files matched", str(len(rows)))], columns=cols, rows=table,
                  note=f"Preview only, nothing changed. Choose 'Change extensions' to apply. {note}")


def confirm(v: dict):
    if v["action"] == ACTIONS[1]:
        return "Rename the files as shown in the preview? A log is saved so you can undo."
    if v["action"] == ACTIONS[2]:
        return "Put back the names from the last change in this folder?"
    return None


SPEC = {
    "slug": "file-extension-changer",
    "name": "File Extension Changer",
    "tagline": "Change extensions in bulk",
    "button": "Run",
    "inputs": [
        Input("folder", "Folder", "folder"),
        Input("from_ext", "Change these extensions", value="jpeg",
              help="One or more, like: jpeg, JPG. Type none for files with no extension. Case is ignored."),
        Input("to_ext", "To this extension", value="jpg", help="Example: jpg, typed in the case you want. Type none to remove the extension."),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("action", "Action", "select", value=ACTIONS[0], options=ACTIONS),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
