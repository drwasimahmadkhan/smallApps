"""Secure File Shredder — shred everything in a folder: dry run first, typed count to confirm, checked passes,
and a report."""
import os
from pathlib import Path

import core
from smallapps_win.files import WalkStats, output_file
from smallapps_win.spec import Input, Result, fail, human_size

LIMITS = ("Limits: on SSDs, USB sticks and memory cards the drive's controller decides where data really goes, so "
          "old copies may survive overwriting; cloud-synced folders keep copies and version history online; File "
          "History, System Restore, backups and the Recycle Bin are not touched. The read-back check may be "
          "answered from Windows' memory rather than the disk.")
REPORT_HEADER = ["File", "Size (bytes)", "Result", "Last pass read back the same"]


def _setup(v: dict, env: dict):
    folder = core.check_folder(v.get("folder"), env)
    plan = core.plan_for(v.get("method") or core.METHOD_NAMES[0])
    types = core.type_filter(v.get("types", ""))
    stats = WalkStats()
    items = core.scan(folder, bool(v.get("subfolders", True)), types, stats)
    report = None
    if (v.get("report") or "").strip():
        report = output_file(v["report"], folder.with_name("shred report.csv"), ".csv")
        if core._inside(report, folder):
            fail("Save the report outside the folder being shredded.")
    return folder, plan, types, stats, items, report


def confirm(v: dict, env: dict | None = None):
    if v.get("action") != core.SHRED:
        return None
    env = dict(os.environ) if env is None else env
    folder, plan, types, _, items, _ = _setup(v, env)
    core.confirm_count(v.get("count", ""), len(items))
    shown = "\n".join(f"  {i.rel}  ({human_size(i.size)})" for i in items[:25])
    more = f"\n  …and {len(items) - 25:,} more, as listed by the dry run" if len(items) > 25 else ""
    what = ("every file" if not types else "every " + ", ".join(sorted(types)) + " file") + \
        (" in it and its subfolders" if v.get("subfolders", True) else " directly in it")
    cloud = ("\n\nThis looks like a cloud-synced folder: the copies and version history kept online are NOT "
             "removed." if core.cloud_like(folder) else "")
    return (f"Permanently destroy {what}?\n{folder}\n\n{len(items):,} file(s), {human_size(sum(i.size for i in items))}, "
            f"overwritten {len(plan)} time(s), then deleted. They do not go to the Recycle Bin and cannot be "
            f"brought back.\n\n{shown}{more}{cloud}")


def compute(v: dict, env: dict | None = None) -> Result:
    env = dict(os.environ) if env is None else env
    action = v.get("action") or core.DRY
    if action not in core.ACTIONS:
        fail("Choose a dry run or Shred now.")
    folder, plan, types, stats, items, report = _setup(v, env)
    if not items:
        fail(f"No {'matching ' if types else ''}files found in {folder}.")
    removed = 0
    if action == core.DRY:
        for it in items:
            it.result = core.pre_check(it) or "would be shredded"
    else:
        core.confirm_count(v.get("count", ""), len(items))
        for it in items:
            core.shred_item(it, plan)
        if v.get("remove_folders", True):
            removed = core.remove_empty_folders(folder, include_top=True, subfolders=bool(v.get("subfolders", True)))
    saved = core.write_report(report, items, REPORT_HEADER) if report else None
    done = [i for i in items if i.result in ("shredded", "would be shredded")]
    skipped = [i for i in items if i.result.startswith(("skipped", "overwritten but NOT"))]
    notes = []
    if action == core.DRY:
        notes.append(f"Dry run: nothing was changed. Check the list; to destroy these files choose 'Shred now' and "
                     f"type {len(items):,} as the number of files.")
    if skipped:
        notes.append(f"{len(skipped)} file(s) were {'or would be ' if action == core.DRY else ''}skipped; the table "
                     "says why.")
    if stats.links:
        notes.append(f"{stats.links} link(s) or junction(s) were not followed (what they point to is not touched).")
    if stats.unreadable:
        notes.append(f"{stats.unreadable} place(s) could not be read and were left alone.")
    if saved:
        notes.append(f"Report saved to {saved}; it lists the file names, so keep it private.")
    notes.append(LIMITS)
    head = "Files that would be shredded" if action == core.DRY else "Files shredded"
    items_out = [(head, f"{len(done):,} of {len(items):,}"),
                 ("Data to overwrite" if action == core.DRY else "Data overwritten", core.summary_bytes(done, len(plan))),
                 ("Passes", ", then ".join(plan)),
                 ("Skipped", f"{len(skipped):,}")]
    if action == core.SHRED:
        bad = [i for i in items if i.verified.startswith("NO")]
        items_out.append(("Read-back check", "every shredded file matched" if not bad else f"{len(bad)} did not match"))
        items_out.append(("Empty folders removed", f"{removed:,}"))
    return Result(items=items_out, columns=["File", "Size", "Result", "Read back"],
                  rows=[[i.rel, human_size(i.size), i.result, i.verified] for i in items], note=" ".join(notes))


SPEC = {
    "slug": "secure-file-shredder",
    "name": "Secure File Shredder",
    "tagline": "Overwrite files before delete",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.DRY, options=core.ACTIONS),
        Input("folder", "Folder to shred", "folder",
              help="Not a drive, Windows, program or app-data folder, and never through links or junctions"),
        Input("subfolders", "Include subfolders", "check", value=True),
        Input("types", "Only these file types (empty = every file)", help="e.g. pdf, docx, jpg"),
        Input("method", "Overwrite", "select", value=core.METHOD_NAMES[0], options=core.METHOD_NAMES),
        Input("count", "To shred: type the number of files the dry run found",
              help="A check that you have seen the list; if the folder changed since, nothing is shredded"),
        Input("remove_folders", "Remove folders left empty (including this folder)", "check", value=True),
        Input("report", "Save a report (CSV, optional)", "savefile", filetypes=[("CSV", "*.csv")],
              help="Lists the file names: keep it private. Never replaces an existing file"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
