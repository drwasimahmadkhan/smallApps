"""Batch File Copier — copy files matching patterns to a target."""
import os
import shutil
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail, human_size

ACTIONS = ["Preview", "Copy files"]


def compute(v: dict) -> Result:
    source = need_folder(v["source"], "source folder")
    t = (v["target"] or "").strip().strip('"')
    if not t:
        fail("Choose the target folder.")
    target = Path(t)
    if target.exists() and not target.is_dir():
        fail(f"The target is a file, not a folder: {target}")
    if not target.exists() and not target.parent.is_dir():
        fail(f"Folder not found: {target.parent}")
    if core._key(target) == core._key(source):
        fail("The target is the source folder. Choose a different target.")
    if v["action"] not in ACTIONS:
        fail("Choose Preview or Copy files.")
    include = core.parse_patterns(v["patterns"], "the patterns", ["*"])
    exclude = core.parse_patterns(v["exclude"], "the exceptions", [])
    skip = target if core._inside(target, source) else None
    found, stats = core.find(source, include, exclude, bool(v["recursive"]), skip)
    if not found:
        fail("No files match the patterns in the source folder.")
    entries = core.plan(found, target, bool(v["keep_structure"]), v["exists"])
    todo = [e for e in entries if e["action"] != "skip"]
    need = sum(e["size"] for e in todo)
    copying = v["action"] == ACTIONS[1]
    if copying and todo:
        try:
            free = shutil.disk_usage(target if target.exists() else target.parent).free
        except OSError:
            free = None
        if free is not None and need > free:
            fail(f"The files need {human_size(need)} but the target drive has only {human_size(free)} free.")
        core.copy_all(entries)
    rows = [[e["rel"], human_size(e["size"]), os.path.relpath(e["dest"], target), e["status"]] for e in entries]
    done = sum(1 for e in entries if e["status"] in ("copied", "replaced"))
    failed = sum(1 for e in entries if e["status"].startswith("failed"))
    skipped = sum(1 for e in entries if e["status"].startswith("skipped"))
    items = [("Copied" if copying else "Will copy", f"{done if copying else len(todo):,}"),
             ("Size", human_size(sum(e["size"] for e in entries if e["status"] in ("copied", "replaced"))
                                 if copying else need)),
             ("Skipped", f"{skipped:,}"), ("Failed", f"{failed:,}"), ("Matching files", f"{len(entries):,}")]
    notes = []
    if not copying:
        notes.append("Preview only: nothing was copied. Choose 'Copy files' to copy.")
    if skip:
        notes.append("The target is inside the source, so it was left out of the search.")
    if stats.unreadable:
        notes.append(f"{stats.unreadable} folder(s) or file(s) could not be read and were left out.")
    if stats.links:
        notes.append(f"{stats.links} link(s) or junction(s) were not followed.")
    notes.append("Copies keep the original modified dates.")
    return Result(items=items, columns=["File", "Size", "Copy to", "Status"], rows=rows, note=" ".join(notes))


def confirm(v: dict):
    if v.get("action") == ACTIONS[1]:
        if v.get("exists") == "Replace":
            return "Copy the matching files and REPLACE any file with the same name in the target?"
        return "Copy the matching files to the target folder?"
    return None


SPEC = {
    "slug": "batch-file-copier",
    "name": "Batch File Copier",
    "tagline": "Copy files matching patterns to a target",
    "button": "Run",
    "inputs": [
        Input("source", "Source folder", "folder"),
        Input("patterns", "Copy files matching", value="*.pdf; *.docx; *.xlsx",
              help="Name patterns separated by ; for example *.jpg; invoice*.pdf"),
        Input("exclude", "Except files matching (optional)", value="~$*; *.tmp", help="Office temp files and the like"),
        Input("target", "Target folder", "folder", help="Created if it does not exist"),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("keep_structure", "Keep the subfolder structure", "check", value=True,
              help="Untick to put every file straight into the target"),
        Input("exists", "If a file is already in the target", "select", value=core.EXISTS[0], options=core.EXISTS),
        Input("action", "Action", "select", value=ACTIONS[0], options=ACTIONS),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
