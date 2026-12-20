"""Folder Watcher — log when files are added or changed."""
import time
from datetime import datetime

import core
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    folder = core.need_folder(v.get("folder"))
    log = core.log_path(v.get("log"))
    ignore = core.patterns(v.get("ignore", ""))
    minutes, interval = core.watch_times(v.get("minutes", "0"), v.get("interval", "10"))
    out = core.run(folder, log, bool(v.get("recursive")), ignore, minutes, interval, datetime.now, time.sleep)
    return result(out, log)


def result(out: core.Outcome, log) -> Result:
    c = core.counts(out.events)
    changes = sum(c.values())
    items = [("Changes found", f"{changes:,}"), ("Added", f"{c[core.ADDED]:,}"), ("Changed", f"{c[core.CHANGED]:,}"),
             ("Removed", f"{c[core.REMOVED]:,}"), ("Renamed or moved", f"{c[core.RENAMED]:,}"),
             ("Files in the folder now", f"{out.files_now:,}")]
    notes = []
    if out.baseline:
        notes.append(out.baseline)
    elif not changes:
        notes.append("No changes since the last check.")
    notes.append(f"Every change is added to {log}.")
    if out.stats.links:
        notes.append(f"{out.stats.links} link(s) or junction(s) were not followed.")
    if out.stats.unreadable:
        notes.append(f"{out.stats.unreadable} folder(s) could not be read (no permission).")
    return Result(items=items, columns=["Time", "Event", "File", "Size", "Details"],
                  rows=[e.row() for e in out.events], note=" ".join(notes))


SPEC = {
    "slug": "folder-watcher",
    "name": "Folder Watcher",
    "tagline": "Log when files are added or changed",
    "button": "Check now",
    "inputs": [
        Input("folder", "Folder to watch", "folder"),
        Input("log", "Log file (.csv)", "file", filetypes=[("CSV log", "*.csv"), ("All files", "*.*")], new_ok=True,
              help="Type a new name to start a new log. A small .snapshot.json file is kept next to it to "
                   "remember the files seen last time"),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("minutes", "Keep watching for (minutes)", value="0",
              help="0 = check once and compare with the last check. Up to 720. The window stays busy while "
                   "watching; closing it stops the watch (changes found so far are already in the log)"),
        Input("interval", "Check every (seconds)", value="10", help="2 to 3600"),
        Input("ignore", "Ignore files named", value=core.DEFAULT_IGNORE,
              help="Patterns separated by ; such as *.tmp. ~$* are Office's lock files"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
