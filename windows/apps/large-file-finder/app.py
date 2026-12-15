"""Large File Finder — list the biggest files on a drive."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size, number


def compute(v: dict) -> Result:
    if not v["folder"].strip():
        fail("Choose a folder or drive.")
    top = number(v["top"], "How many files", integer=True, minimum=1, maximum=5000)
    min_mb = number(v["min_mb"], "Minimum size (MB)", minimum=0)
    found = core.largest(Path(v["folder"].strip()), top, int(min_mb * 1024 * 1024))
    rows = [[human_size(s), core.age_text(m), p.name, str(p.parent)] for s, p, m in found]
    return Result(items=[("Total of these files", human_size(sum(s for s, _, _ in found))), ("Files listed", str(len(found)))],
                  columns=["Size", "Last changed", "Name", "Folder"], rows=rows)


SPEC = {
    "slug": "large-file-finder",
    "name": "Large File Finder",
    "tagline": "List the biggest files on a drive",
    "button": "Find",
    "inputs": [
        Input("folder", "Folder or drive", "folder"),
        Input("top", "How many files", value="100"),
        Input("min_mb", "Minimum size (MB)", value="10"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
