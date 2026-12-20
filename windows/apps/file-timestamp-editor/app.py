"""File Timestamp Editor — change created and modified dates."""
import os
from datetime import datetime

import core
from smallapps_win.spec import Input, Result, fail

MODES = {"Set to a date and time": "set", "Shift by an amount": "shift",
         "Photo's taken date (EXIF)": "exif", "Created date = modified date": "copy"}
WHICH = {"Modified and created": "both", "Modified only": "modified", "Created only": "created"}
ACTIONS = ["Preview", "Apply changes"]


def _fmt(ts):
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S") if ts is not None else ""


def compute(v: dict) -> Result:
    mode = MODES.get(v["mode"])
    which = WHICH.get(v["which"])
    if not mode:
        fail("Choose what to change the dates to.")
    if not which:
        fail("Choose which dates to change.")
    if v["action"] not in ACTIONS:
        fail("Choose Preview or Apply changes.")
    if mode == "copy":
        which = "created"
    if which != "modified" and os.name != "nt":
        fail("Changing the created date works only on Windows. Choose 'Modified only'.")
    when = core.parse_when(v["when"]) if mode == "set" else None
    shift = core.parse_shift(v["shift"]) if mode == "shift" else 0
    paths, root, stats = core.collect(v["files"], v["folder"], v["pattern"], bool(v["recursive"]))
    entries = core.plan(paths, mode, which, when, shift)
    applying = v["action"] == ACTIONS[1]
    if applying:
        core.apply(entries)
    rows = []
    for e in entries:
        p = e["path"]
        try:
            name = os.path.relpath(p, root) if root and not os.path.relpath(p, root).startswith("..") else str(p)
        except ValueError:
            name = str(p)
        rows.append([name, _fmt(e["old_m"]), _fmt(e["new_m"]) or "(same)", _fmt(e["old_c"]) or "unknown",
                     _fmt(e["new_c"]) or "(same)", e["status"]])
    count = lambda s: sum(1 for e in entries if e["status"] == s)  # noqa: E731
    skipped = sum(1 for e in entries if e["status"].startswith("skipped"))
    failed = sum(1 for e in entries if e["status"].startswith("failed"))
    items = [("Changed" if applying else "Will change", str(count("changed") if applying else count("will change"))),
             ("Already right", str(count("already right"))), ("Skipped", str(skipped)), ("Failed", str(failed)),
             ("Files", str(len(entries))),
             ("Links and junctions not followed", str(stats.links)), ("Folders that could not be read", str(stats.unreadable))]
    note = ("Preview only: nothing was changed. Choose 'Apply changes' to write the new dates. " if not applying else "")
    note += "Dates are in this computer's local time. The last-opened date is kept."
    return Result(items=items, columns=["File", "Modified", "New modified", "Created", "New created", "Status"],
                  rows=rows, note=note)


def confirm(v: dict):
    if v.get("action") == ACTIONS[1]:
        return "Write the new dates to every listed file? Run Preview first to check them."
    return None


SPEC = {
    "slug": "file-timestamp-editor",
    "name": "File Timestamp Editor",
    "tagline": "Change created and modified dates",
    "button": "Run",
    "inputs": [
        Input("files", "Files", "files", help="Pick files, or use a folder below"),
        Input("folder", "Or a folder", "folder"),
        Input("pattern", "Only files matching (folder)", value="*", help="Example: *.jpg; *.mp4"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("mode", "Change dates to", "select", value="Set to a date and time", options=list(MODES)),
        Input("which", "Which dates", "select", value="Modified and created", options=list(WHICH)),
        Input("when", "Date and time (for 'Set to')", value="2024-01-01 09:00",
              help="YYYY-MM-DD HH:MM or DD/MM/YYYY HH:MM, local time"),
        Input("shift", "Shift by (for 'Shift by')", value="+1 hour",
              help="Examples: +2 days, -1d 3h, +45 min, -1:30 (a camera clock that was wrong)"),
        Input("action", "Action", "select", value=ACTIONS[0], options=ACTIONS),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
