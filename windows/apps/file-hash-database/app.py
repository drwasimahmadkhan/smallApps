"""File Hash Database — save hashes and detect file changes later."""
import os
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail, human_size

ACTIONS = ["Check for changes", "Save the list (replaces a saved list)"]
DEFAULT_NAME = "file-hashes.csv"


def _date(t):
    return datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M") if t is not None else ""


def db_path(value: str, folder: Path) -> Path:
    v = (value or "").strip().strip('"')
    p = Path(v) if v else folder / DEFAULT_NAME
    if p.suffix.lower() != ".csv":
        p = p.with_name(p.name + ".csv")
    if p.is_dir():
        fail(f"The list file is a folder: {p}")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"])
    if v["action"] not in ACTIONS:
        fail("Choose Check or Save.")
    db = db_path(v["database"], folder)
    skip_files = {os.path.normcase(os.path.abspath(x)) for x in (db, db.with_name(db.name + ".saving"))}
    files, errors = core.scan(folder, bool(v["recursive"]), core.parse_patterns(v["skip"]), skip_files)
    if v["action"] == ACTIONS[1]:
        if not files:
            fail("There are no files in this folder to save.")
        records, bad = core.build(files)
        core.write_db(db, folder, records)
        rows = [["Saved", r[3], r[0][:16] + "…", human_size(r[1]), _date(r[2])] for r in sorted(records, key=lambda r: r[3].casefold())]
        rows += [["Unreadable", rel, why, "", ""] for rel, why in bad]
        note = (f"Saved the SHA-256 hash of every file to {db}. Run 'Check for changes' later to find what changed. "
                + (f"{len(bad)} file(s) could not be read and are not in the list." if bad else ""))
        return Result(items=[("Files saved", f"{len(records):,}"), ("Total size", human_size(sum(r[1] for r in records))),
                             ("Unreadable", str(len(bad) + errors)), ("List file", str(db))],
                      columns=["Status", "Path", "SHA-256 (start)", "Size", "Modified"], rows=rows, note=note.strip())
    saved, header = core.read_db(db)
    rows = core.check(saved, files, bool(v["quick"]))
    count = {s: 0 for s in (core.UNCHANGED, core.CHANGED, core.CORRUPT, core.NEW, core.MISSING, core.MOVED, core.UNREADABLE)}
    for r in rows:
        count[r[0]] += 1
    shown = [list(r[:3]) + [human_size(r[3]) if r[3] is not None else "", _date(r[4]), _date(r[5])]
             for r in rows if v["show_all"] or r[0] != core.UNCHANGED]
    problems = sum(count[s] for s in (core.CHANGED, core.CORRUPT, core.MISSING, core.MOVED, core.NEW))
    items = [("Changes found", str(problems)), ("Unchanged", f"{count[core.UNCHANGED]:,}"),
             ("Changed", f"{count[core.CHANGED]:,}"),
             ("Changed without a new date", f"{count[core.CORRUPT]:,}"),
             ("New / missing / renamed", f"{count[core.NEW]} / {count[core.MISSING]} / {count[core.MOVED]}")]
    notes = [header.split("|", 2)[-1].strip().replace("saved:", "List saved") + "."]
    if not problems and not count[core.UNREADABLE]:
        notes.append("Every file matches the saved list.")
    if count[core.CORRUPT]:
        notes.append("Files whose content changed while their date stayed the same may be damaged: restore them "
                     "from a backup.")
    if count[core.UNREADABLE] or errors:
        notes.append(f"{count[core.UNREADABLE] + errors} item(s) could not be read.")
    notes.append("The saved list was not changed; choose Save to make the current state the new list.")
    return Result(items=items, columns=["Status", "Path", "Detail", "Size", "Saved date", "Date now"], rows=shown,
                  note=" ".join(notes))


def confirm(v: dict):
    if v.get("action") == ACTIONS[1]:
        return "Save the current hashes? A list saved earlier at the same place will be replaced."
    return None


SPEC = {
    "slug": "file-hash-database",
    "name": "File Hash Database",
    "tagline": "Save hashes and detect file changes later",
    "button": "Run",
    "inputs": [
        Input("folder", "Folder", "folder", help="For example your scanned documents or a backup drive"),
        Input("action", "Action", "select", value=ACTIONS[1], options=ACTIONS),
        Input("database", "List file (optional)", "savefile", filetypes=[("CSV", "*.csv")],
              help=f"Default: {DEFAULT_NAME} inside the folder (it is never counted as a changed file)"),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("skip", "Skip files matching", value="Thumbs.db; desktop.ini; ~$*; *.tmp"),
        Input("quick", "Quick check: skip files whose size and date match", "check", value=False,
              help="Faster, but cannot find damage that kept the date"),
        Input("show_all", "List unchanged files too", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
