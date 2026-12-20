"""File Attribute Manager — set read-only, hidden and archive flags in bulk."""
import os

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail

ACTIONS = ["Preview", "Apply changes"]


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"])
    if v["action"] not in ACTIONS:
        fail("Choose Preview or Apply changes.")
    add, remove = core.changes({k: v.get(k) for k, _, _ in core.FLAGS})
    res = core.plan(folder, core.parse_patterns(v["pattern"]), v["apply_to"], add, remove, bool(v["recursive"]))
    todo = res["todo"]
    applying = v["action"] == ACTIONS[1]
    status = core.apply(todo) if applying else ["will change"] * len(todo)
    rows = [[os.path.relpath(p, folder), kind, core.flag_text(old), core.flag_text(new), s]
            for (p, kind, old, new), s in zip(todo[:core.MAX_ROWS], status)]
    failed = sum(1 for s in status if s.startswith("failed"))
    done = len(todo) - failed
    items = [("Changed" if applying else "Will change", f"{done if applying else len(todo):,}"),
             ("Already as asked", f"{res['unchanged']:,}"),
             ("Matching items", f"{res['matched']:,}"),
             ("Failed", f"{failed:,}")]
    notes = []
    if not res["matched"]:
        notes.append("No items match the pattern.")
    elif not todo:
        notes.append("Every matching item already has these flags.")
    elif not applying:
        notes.append("Preview only: nothing was changed. Choose 'Apply changes' to change the flags.")
    if len(todo) > core.MAX_ROWS:
        notes.append(f"Only the first {core.MAX_ROWS:,} items are listed.")
    if res["links"]:
        notes.append(f"{res['links']} link(s) or junction(s) were left alone.")
    if res["errors"]:
        notes.append(f"{res['errors']} item(s) could not be read.")
    notes.append("Flags: R read-only, H hidden, S system, A archive.")
    return Result(items=items, columns=["Path", "Kind", "Before", "After", "Status"], rows=rows, note=" ".join(notes))


def confirm(v: dict):
    if v.get("action") == ACTIONS[1]:
        return "Change the flags of every matching item as chosen? Run Preview first to see the list."
    return None


SPEC = {
    "slug": "file-attribute-manager",
    "name": "File Attribute Manager",
    "tagline": "Set read-only, hidden and archive flags in bulk",
    "button": "Run",
    "inputs": [
        Input("folder", "Folder or drive", "folder"),
        Input("pattern", "Only items matching", value="*", help="Example: *.docx; *.xlsx. Blank or * = everything"),
        Input("apply_to", "Apply to", "select", value=core.APPLY_TO[0], options=core.APPLY_TO),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("readonly", "Read-only", "select", value=core.CHOICES[0], options=core.CHOICES),
        Input("hidden", "Hidden", "select", value=core.CHOICES[0], options=core.CHOICES,
              help="To recover folders hidden by the USB shortcut virus: Clear Hidden and Clear System"),
        Input("system", "System", "select", value=core.CHOICES[0], options=core.CHOICES),
        Input("archive", "Archive (backup needed)", "select", value=core.CHOICES[0], options=core.CHOICES),
        Input("action", "Action", "select", value=ACTIONS[0], options=ACTIONS),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
