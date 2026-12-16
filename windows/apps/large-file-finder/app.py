"""Large File Finder — list the biggest files on a drive."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size, number


def compute(v: dict, now: float | None = None) -> Result:
    folder = (v["folder"] or "").strip().strip('"')
    if not folder:
        fail("Choose a folder or drive.")
    top = number(v["top"], "How many files", integer=True, minimum=1, maximum=5000)
    min_mb = number(v["min_mb"], "Minimum size (MB)", minimum=0, maximum=10 * 1024 * 1024)
    types = core.parse_types(v.get("types", ""))
    stats: dict = {}
    found, scanned, scanned_bytes = core.largest(Path(folder), top, int(min_mb * 1024 * 1024), types, stats)
    rows = [[human_size(s), datetime.fromtimestamp(m).strftime("%Y-%m-%d"), core.age_text(m, now), p.name, str(p.parent)]
            for s, p, m in found]
    listed = sum(s for s, _, _ in found)
    share = f"{listed / scanned_bytes * 100:.1f}%" if scanned_bytes else "—"
    notes = [] if found else [f"No files of at least {min_mb:g} MB found."]
    if stats["unreadable"]:
        notes.append(f"{stats['unreadable']} item(s) could not be read (no permission or in use).")
    if stats["links"]:
        notes.append(f"{stats['links']} link(s) or junction(s) were not followed, so nothing is counted twice.")
    note = " ".join(notes)
    return Result(items=[("Total of these files", human_size(listed)), ("Files listed", str(len(found))),
                         ("Share of all scanned bytes", share), ("Files scanned", f"{scanned:,}")],
                  columns=["Size", "Last changed", "Age", "Name", "Folder"], rows=rows, note=note)


SPEC = {
    "slug": "large-file-finder",
    "name": "Large File Finder",
    "tagline": "List the biggest files on a drive",
    "button": "Find",
    "inputs": [
        Input("folder", "Folder or drive", "folder"),
        Input("top", "How many files", value="100"),
        Input("min_mb", "Minimum size (MB)", value="10"),
        Input("types", "Only these file types (optional)", value="", help="Example: mp4, mkv, iso. Blank = all files"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
