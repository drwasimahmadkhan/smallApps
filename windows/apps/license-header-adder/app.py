"""License Header Adder — add license headers to source files."""
from datetime import date

import core
from smallapps_win.files import WalkStats, need_folder
from smallapps_win.spec import Input, Result, fail


def compute(v: dict, today: date | None = None) -> Result:
    today = today or date.today()
    action = v.get("action") or core.PREVIEW
    if action not in core.ACTIONS:
        fail("Choose Preview, Add or Remove.")
    folder = need_folder(v.get("folder"), "project folder")
    types = core.parse_types(v.get("types"))
    year = core.parse_year(v.get("year") or str(today.year))
    header = core.header_lines(v.get("license") or "MIT", v.get("holder"), year, v.get("custom"))
    stats = WalkStats()
    mode = core.REMOVE if action == core.REMOVE else core.ADD
    plans = core.plan_folder(folder, types, core.parse_skip(v.get("skip")), header, mode, stats)
    if not plans:
        fail(f"No {', '.join('.' + t for t in types)} files found in {folder} (outside the skipped folders).")
    todo = [p for p in plans if p.status in ("add", "remove")]
    done = failed = 0
    rows = []
    for p in plans:
        status = p.status
        if action != core.PREVIEW and status in ("add", "remove"):
            err = core.write(p)
            if err:
                status, failed = err, failed + 1
            else:
                status, done = ("header added" if status == "add" else "header removed"), done + 1
        elif action == core.PREVIEW and status in ("add", "remove"):
            status = "will add the header" if status == "add" else "will remove the header"
        rows.append([p.rel, status, p.style])
    skipped = sum(1 for p in plans if p.status not in ("add", "remove"))
    verb = "removed" if mode == core.REMOVE else "added"
    if action == core.PREVIEW:
        items = [("Files to change", str(len(todo)))]
    else:
        items = [(f"Headers {verb}", str(done)), ("Failed", str(failed))]
    items += [("Skipped", str(skipped)), ("Files of these types", str(len(plans)))]
    sample_ext = "py" if "py" in types else types[0]
    notes = []
    if action == core.PREVIEW:
        notes.append("Preview only: nothing was changed. Choose Add headers to write them. Commit your work first "
                     "so the change is easy to review and undo.")
    if stats.links:
        notes.append(f"{stats.links} link(s)/junction(s) were not followed.")
    if stats.unreadable:
        notes.append(f"{stats.unreadable} item(s) could not be read.")
    return Result(items=items, text="Header (shown for ." + sample_ext + " files):\n" + "\n".join(core.comment(sample_ext, header)),
                  columns=["File", "Result", "Comment style"], rows=rows, note=" ".join(notes))


def confirm(v: dict):
    a = v.get("action")
    if a == core.ADD:
        return "Add the header to the top of every listed file that does not have one? Files are changed in place."
    if a == core.REMOVE:
        return "Remove this exact header from the top of the files that have it? Files are changed in place."
    return None


SPEC = {
    "slug": "license-header-adder",
    "name": "License Header Adder",
    "tagline": "Add license headers to source files",
    "button": "Run",
    "inputs": [
        Input("folder", "Project folder", "folder"),
        Input("types", "File types", value=core.DEFAULT_TYPES, help="Comma separated; each gets its own comment style"),
        Input("license", "License", "select", value="MIT", options=core.LICENSES,
              help="Adds 'Copyright (c) year holder' and an SPDX-License-Identifier line"),
        Input("holder", "Copyright holder", help="Your name or your company's"),
        Input("year", "Year", help="2026 or 2020-2026. Empty = this year"),
        Input("custom", "My own header text", "multiline", help="Only for 'My own text below'. {year} and {holder} are filled in"),
        Input("skip", "Skip folders named", value=core.DEFAULT_SKIP),
        Input("action", "Action", "select", value=core.PREVIEW, options=core.ACTIONS,
              help="Files that already have a copyright or license notice are never changed"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
