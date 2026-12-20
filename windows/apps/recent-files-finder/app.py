"""Recent Files Finder — files changed in the last days."""
import time
from datetime import datetime

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, human_size, number


def compute(v: dict, now: float | None = None) -> Result:
    folder = need_folder(v["folder"], "folder or drive")
    days = number(v["days"], "Changed in the last (days)", positive=True, maximum=36500)
    limit = number(v["limit"], "Show at most", integer=True, minimum=1, maximum=20000)
    types = core.parse_types(v["types"])
    now = time.time() if now is None else now
    res = core.find_recent(folder, days, now, types, bool(v["recursive"]), bool(v["skip_noisy"]))
    found = res["found"]
    shown = found[:limit]
    rows = [[datetime.fromtimestamp(m).strftime("%Y-%m-%d %H:%M"), core.age_text(m, now), human_size(s), p.name,
             str(p.parent)] for m, s, p in shown]
    since = datetime.fromtimestamp(now - days * core.DAY).strftime("%Y-%m-%d %H:%M")
    notes = [f"Showing files modified since {since} ({days:g} x 24 hours), newest first."]
    if len(found) > limit:
        notes.append(f"Only the newest {limit:,} of {len(found):,} are listed.")
    if res["future"]:
        notes.append(f"{res['future']} file(s) have a date in the future (a wrong clock or camera date); "
                     "they are listed at the top.")
    if res["errors"]:
        notes.append(f"{res['errors']} folder(s) or file(s) could not be read and were skipped.")
    if res["skipped"]:
        notes.append(f"{res['skipped']} hidden or system folder(s) were not searched; untick the skip box to include them.")
    if not found:
        notes.append("No files changed in that time.")
    # a file with a wrong future date is not the newest real change
    real = [m for m, _, _ in found if m <= now + 60]
    newest = datetime.fromtimestamp(real[0]).strftime("%Y-%m-%d %H:%M") if real else "—"
    return Result(items=[("Files found", f"{len(found):,}"), ("Their total size", human_size(sum(s for _, s, _ in found))),
                         ("Newest change", newest), ("Files checked", f"{res['scanned']:,}")],
                  columns=["Modified", "Age", "Size", "Name", "Folder"], rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "recent-files-finder",
    "name": "Recent Files Finder",
    "tagline": "Files changed in the last days",
    "button": "Find",
    "inputs": [
        Input("folder", "Folder or drive", "folder"),
        Input("days", "Changed in the last (days)", value="7", help="Decimals work too: 0.5 = the last 12 hours"),
        Input("types", "Only these file types (optional)", help="Example: docx, xlsx, pdf. Blank = all files"),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("skip_noisy", "Skip hidden files and system folders (AppData, Temp, .git, Recycle Bin)", "check", value=True),
        Input("limit", "Show at most", value="1000"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
