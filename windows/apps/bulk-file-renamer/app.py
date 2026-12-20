"""Bulk File Renamer — rename many files with patterns, numbering and preview."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, number

LOG = core.LOG


def compute(v: dict) -> Result:
    if not (v["folder"] or "").strip():
        fail("Choose a folder.")
    folder = Path(v["folder"].strip().strip('"'))
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    if v["mode"] == "Undo last rename":
        log = folder / LOG
        if not log.exists():
            fail("No rename log found in this folder.")
        n, missing = core.undo(folder, log)
        log.unlink()
        return Result(items=[("Files restored", str(n)), ("Not found (left as they are)", str(len(missing)))],
                      columns=["Name in the log not found in the folder"] if missing else [],
                      rows=[[m] for m in missing],
                      note="Files that were moved, renamed again or deleted since the rename could not be restored."
                      if missing else "")
    start = number(v["start"], "Start number", integer=True, minimum=0, maximum=1_000_000_000)
    rows = core.plan(folder, v["pattern"], v["template"], start, v["find"], v["replace"], v["case"], v["regex"])
    if not rows:
        fail("No files match in this folder.")
    problems = sum(1 for r in rows if r[2])
    changes = sum(1 for p, nn, _ in rows if p.name != nn)
    table = [[p.name, nn, prob or ("unchanged" if p.name == nn else "ok")] for p, nn, prob in rows]
    if v["mode"] == "Rename files" and not problems:
        if (folder / LOG).exists() and not core.is_own_log(folder / LOG):
            fail(f"A file named {LOG} is already in the folder and is not this app's undo log. "
                 "Rename or move it first, so it is not replaced.")
        n = core.apply(rows, folder / LOG)
        return Result(items=[("Files renamed", str(n))], columns=["Old name", "New name", "Status"], rows=table,
                      note=f"An undo log was saved as {LOG} in the folder.")
    return Result(items=[("Files to rename", str(changes)), ("Problems", str(problems))],
                  columns=["Old name", "New name", "Status"], rows=table,
                  note="Preview only. Choose 'Rename files' to apply." if not problems else "Fix the problems before renaming.")


def confirm(v: dict):
    if v["mode"] == "Rename files":
        return "Rename the files as shown in the preview? An undo log will be saved."
    return None


SPEC = {
    "slug": "bulk-file-renamer",
    "name": "Bulk File Renamer",
    "tagline": "Rename many files with patterns, numbering and preview",
    "button": "Run",
    "inputs": [
        Input("folder", "Folder", "folder"),
        Input("pattern", "Only files matching", value="*", help="Example: *.jpg or *.jpg;*.png"),
        Input("template", "New name template", value="{name}",
              help="Tokens: {name} original name, {n} or {n:3} counter, {date} modified date, {ext} extension"),
        Input("start", "Counter starts at", value="1"),
        Input("find", "Find in name"),
        Input("replace", "Replace with"),
        Input("regex", "Find is a regular expression", "check", False),
        Input("case", "Change case", "select", "keep", ["keep", "lower", "upper", "title"]),
        Input("mode", "Action", "select", "Preview", ["Preview", "Rename files", "Undo last rename"]),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
