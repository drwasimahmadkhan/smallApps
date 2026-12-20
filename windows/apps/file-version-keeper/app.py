"""File Version Keeper — keep timestamped copies of a file."""
from datetime import datetime

import core
from smallapps_win.spec import Input, Result, fail, human_size


def compute(v: dict, now: datetime | None = None) -> Result:
    now = now or datetime.now()
    file = core.need_file(v.get("file"))
    vdir = core.versions_dir(file, v.get("folder"))
    action = v.get("action") or core.SAVE
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    keep = core.keep_count(v.get("keep", "0"))
    notes = []
    if action == core.SAVE:
        _, msg = core.save(file, vdir, now)
        notes.append(msg)
    elif action == core.RESTORE:
        _, msg = core.restore(file, vdir, v.get("which"), now, bool(v.get("in_place")))
        notes.append(msg)
    versions = core.list_versions(file, vdir)
    if v.get("prune") and keep and action != core.LIST:
        gone, bad = core.prune(versions, keep)
        if gone:
            notes.append(f"Deleted {len(gone)} older version(s), keeping the newest {keep}.")
        if bad:
            notes.append(f"{len(bad)} old version(s) could not be deleted (in use or read-only).")
        versions = core.list_versions(file, vdir)
    elif keep and len(versions) > keep:
        notes.append(f"{len(versions) - keep} version(s) are older than the newest {keep}; tick the delete option "
                     "to remove them.")
    current = core.sha256(file)
    rows = []
    for i, ver in enumerate(versions, 1):
        same = "yes" if ver.size == file.stat().st_size and core.sha256(ver.path) == current else ""
        rows.append([i, ver.saved.strftime("%Y-%m-%d %H:%M:%S"), human_size(ver.size), same, ver.path.name])
    items = [("Versions kept", str(len(versions))),
             ("Newest version", versions[0].saved.strftime("%Y-%m-%d %H:%M:%S") if versions else "none yet"),
             ("Space used by versions", human_size(sum(x.size for x in versions))),
             ("Versions folder", str(vdir))]
    return Result(items=items, columns=["#", "Saved at", "Size", "Same as the file now", "Version file"],
                  rows=rows, note=" ".join(notes))


def confirm(v: dict):
    if v.get("action") == core.RESTORE and v.get("in_place"):
        return ("Put the chosen version back in place of the file? The file as it is now is saved as a version "
                "first, so you can go back.")
    if v.get("prune") and v.get("action") != core.LIST and str(v.get("keep", "")).strip() not in ("", "0"):
        return f"Delete versions older than the newest {str(v.get('keep')).strip()}? They cannot be brought back."
    return None


SPEC = {
    "slug": "file-version-keeper",
    "name": "File Version Keeper",
    "tagline": "Keep timestamped copies of a file",
    "button": "Go",
    "inputs": [
        Input("file", "File", "file"),
        Input("action", "What to do", "select", value=core.SAVE, options=core.ACTIONS),
        Input("folder", "Versions folder (optional)", "folder",
              help="Empty = a '<file name> versions' folder next to the file"),
        Input("keep", "Versions to keep", value="0", help="0 = keep them all"),
        Input("prune", "Delete versions older than that", "check", value=False),
        Input("which", "Version to restore", value="1",
              help="Its number in the list (1 = newest) or its file name"),
        Input("in_place", "Put it back in place of the file (otherwise a '(restored ...)' copy is made)", "check",
              value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
