"""Log File Viewer — tail and filter big log files."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size, number


def compute(v: dict) -> Result:
    name = (v["file"] or "").strip().strip('"')
    if not name:
        fail("Choose a log file.")
    last = number(v["last"], "Show the last … lines", integer=True, minimum=1, maximum=5000)
    if v["level"] not in core.MINIMUM:
        fail("Choose which levels to show.")
    regex, case = bool(v["regex"]), bool(v["match_case"])
    include = core.make_filter(v["contains"], regex, case, "Only lines containing")
    exclude = core.make_filter(v["hide"], regex, case, "Hide lines containing")
    path = Path(name)
    res = core.scan(path, last, core.MINIMUM[v["level"]], include, exclude)
    c = res["counts"]
    filtered = include or exclude or core.MINIMUM[v["level"]]
    notes = []
    if not res["total"]:
        notes.append("The file is empty.")
    elif not res["matched"]:
        notes.append("No lines match these filters.")
    elif res["matched"] > len(res["rows"]):
        notes.append(f"Showing the last {len(res['rows']):,} of {res['matched']:,} "
                     f"{'matching ' if filtered else ''}lines; the newest is at the bottom.")
    notes.append("Levels are read from words like ERROR, WARN and INFO near the start of each line; "
                 "indented and stack-trace lines count with the entry above them.")
    return Result(items=[("Lines shown", f"{len(res['rows']):,}"),
                         ("Matching lines", f"{res['matched']:,} of {res['total']:,}"),
                         ("Errors and worse in file", f"{c[4] + c[5]:,}"), ("Warnings in file", f"{c[3]:,}"),
                         ("File size", human_size(path.stat().st_size))],
                  columns=["Line", "Level", "Text"], rows=[list(r) for r in res["rows"]], note=" ".join(notes))


SPEC = {
    "slug": "log-file-viewer",
    "name": "Log File Viewer",
    "tagline": "Tail and filter big log files",
    "button": "Show",
    "inputs": [
        Input("file", "Log file", "file", filetypes=[("Logs", "*.log;*.txt;*.out;*.err"), ("All files", "*.*")],
              help="Any size: the file is read once, line by line"),
        Input("last", "Show the last … lines", value="200", help="Of the lines that pass the filters (up to 5,000)"),
        Input("level", "Levels", "select", "All lines", options=list(core.MINIMUM)),
        Input("contains", "Only lines containing (optional)", value=""),
        Input("hide", "Hide lines containing (optional)", value="", help="Example: health check"),
        Input("regex", "Filters are regular expressions", "check", False),
        Input("match_case", "Match case", "check", False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
