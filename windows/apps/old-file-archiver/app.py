"""Old File Archiver — move files older than N days to an archive."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size, number

ACTIONS = ["Preview", "Move them to the archive", "Put back everything in the archive log"]


def compute(v: dict, now: float | None = None) -> Result:
    raw = (v.get("folder") or "").strip().strip('"')
    if not raw:
        fail("Choose the folder to archive from.")
    folder = Path(raw)
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    arc_raw = (v.get("archive") or "").strip().strip('"')
    archive = Path(arc_raw) if arc_raw else folder.parent / f"{folder.name or 'folder'} archive"
    action = v.get("action", ACTIONS[0])
    if action == ACTIONS[2]:
        done, problems = core.restore(archive)
        return Result(items=[("Files put back", str(done)), ("Not put back", str(len(problems))), ("Archive", str(archive))],
                      columns=["Problem"], rows=[[p] for p in problems])
    days = number(v.get("days", "365"), "Older than (days)", minimum=1, maximum=36500)
    rows = core.plan(folder, archive, days, v.get("pattern", "*"), bool(v.get("subfolders", True)),
                     bool(v.get("hidden")), now)
    total = sum(r["size"] for r in rows)
    first = ("Files to archive", f"{len(rows):,}")
    note = "No files are that old." if not rows else f"Preview only. Files would move to {archive}, keeping their sub-folders."
    if action == ACTIONS[1] and rows:
        moved, failed = core.move(rows, archive)
        first = ("Files moved", f"{moved:,} of {len(rows):,}")
        note = (f"Moved to {archive}. The list of moves is in {core.LOG} there; choose '{ACTIONS[2]}' to undo."
                + (f" {failed} file(s) could not be moved." if failed else ""))
    oldest = max(rows, key=lambda r: r["age"]) if rows else None
    table = [[str(r["rel"]), human_size(r["size"]), datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d"), f"{r['age']:.0f}",
              r["status"] or "to move"] for r in rows]
    return Result(items=[first, ("Space they take", human_size(total)),
                         ("Oldest", f"{oldest['rel']} ({oldest['age']:.0f} days)" if oldest else "—"),
                         ("Archive folder", str(archive))],
                  columns=["File", "Size", "Last changed", "Age (days)", "Status"], rows=table, note=note)


def confirm(v: dict):
    if v.get("action") == ACTIONS[1]:
        return "Move the old files to the archive folder? A log is kept there so you can put them back."
    if v.get("action") == ACTIONS[2]:
        return "Move every logged file from the archive back to where it was?"
    return None


SPEC = {
    "slug": "old-file-archiver",
    "name": "Old File Archiver",
    "tagline": "Move files older than N days to an archive",
    "button": "Run",
    "inputs": [
        Input("folder", "Folder to tidy", "folder"),
        Input("days", "Older than (days)", value="365", help="Uses the date the file was last changed. 365 = one year."),
        Input("pattern", "Only files matching", value="*", help="Example: *.pdf;*.docx;*.xlsx"),
        Input("subfolders", "Include subfolders (kept as the same folders in the archive)", "check", True),
        Input("hidden", "Include hidden and system files", "check", False),
        Input("archive", "Archive folder (optional)", "folder",
              help="Default: '<folder> archive' next to the folder. Can be on another drive."),
        Input("action", "Action", "select", ACTIONS[0], ACTIONS),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
