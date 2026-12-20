"""Folder Sync (Mirror) — one-way mirror of a folder to a backup drive."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail, human_size

ACTIONS = ["Preview", "Mirror now"]


def compute(v: dict, now: datetime | None = None) -> Result:
    source = need_folder(v["source"], "source folder")
    b = (v["backup"] or "").strip().strip('"')
    if not b:
        fail("Choose the backup folder.")
    backup = Path(b)
    if backup.exists() and not backup.is_dir():
        fail(f"The backup is a file, not a folder: {backup}")
    if not backup.exists() and not backup.parent.is_dir():
        fail(f"Folder not found: {backup.parent}. Is the backup drive plugged in?")
    if v["extras"] not in core.EXTRAS:
        fail("Choose what to do with files that are only in the backup.")
    removing = v["extras"] != core.EXTRAS[0]
    if removing and backup.resolve().parent == backup.resolve():
        fail("The backup is the top of a drive, so removing extra files there would remove everything else on it. "
             "Choose a folder on the drive, for example E:\\Backup\\Documents.")
    if core.inside(source, backup) or core.inside(backup, source):
        fail("The source and the backup must be two separate folders, neither inside the other.")
    if v["compare"] not in core.COMPARE:
        fail("Choose how to compare files.")
    if v["action"] not in ACTIONS:
        fail("Choose Preview or Mirror now.")
    p = core.plan(source, backup, core.parse_patterns(v["skip"]), v["compare"] == core.COMPARE[1])
    ops = p["ops"]
    if removing and p["source_files"] == 0 and p["backup_files"] > 0:
        fail("The source folder has no files, so mirroring would empty the backup. Check the source drive.")
    mirroring = v["action"] == ACTIONS[1]
    status = core.run(source, backup, ops, v["extras"], now or datetime.now()) if mirroring else []
    if not mirroring:
        will = {core.NEW: "will copy", core.CHANGED: "will update", core.NEWDIR: "will create",
                core.CONFLICT: "will skip"}
        extra_word = {core.EXTRAS[0]: "will keep", core.EXTRAS[1]: "will move to " + core.REMOVED,
                      core.EXTRAS[2]: "will DELETE"}[v["extras"]]
        status = [will.get(k, extra_word) for k, *_ in ops]
    rows = [[k, rel, (d + "; " if d else "") + s, human_size(size) if size is not None else ""]
            for (k, rel, d, size, _), s in zip(ops, status)]
    n = lambda kind: sum(1 for o in ops if o[0] == kind)  # noqa: E731
    copy_bytes = sum(o[3] for o in ops if o[0] in (core.NEW, core.CHANGED))
    failed = sum(1 for s in status if s.startswith("failed"))
    items = [("New files", str(n(core.NEW))), ("Changed files", str(n(core.CHANGED))),
             ("Only in the backup", f"{n(core.EXTRA)} file(s), {n(core.EXTRADIR)} folder(s)"),
             ("Already the same", f"{p['same']:,}"), ("To copy", human_size(copy_bytes)), ("Failed", str(failed))]
    notes = []
    if not mirroring:
        notes.append("Preview only: nothing was changed. Choose 'Mirror now' to copy.")
    elif not failed:
        notes.append("The backup now mirrors the source." if not n(core.CONFLICT) else "Done, except the conflicts listed.")
    if p["errors"]:
        notes.append(f"{p['errors']} item(s) could not be read and were left alone.")
    if p["links"]:
        notes.append(f"{p['links']} link(s) or junction(s) were found; they are never followed, copied, replaced "
                     "or removed.")
    notes.append("Skipped names are never copied or removed. The source is never changed.")
    return Result(items=items, columns=["Action", "Path", "Detail", "Size"], rows=rows, note=" ".join(notes))


def confirm(v: dict):
    if v.get("action") != ACTIONS[1]:
        return None
    if v.get("extras") == core.EXTRAS[2]:
        return ("Mirror now and PERMANENTLY DELETE files that are only in the backup? "
                "Run Preview first to see which files that is.")
    return "Copy new and changed files to the backup now? Changed files in the backup are replaced."


SPEC = {
    "slug": "folder-sync-mirror",
    "name": "Folder Sync (Mirror)",
    "tagline": "One-way mirror of a folder to a backup drive",
    "button": "Run",
    "inputs": [
        Input("source", "Source folder", "folder", help="The folder you work in, for example D:\\Documents"),
        Input("backup", "Backup folder", "folder", help="For example E:\\Backup\\Documents on a USB drive"),
        Input("compare", "Compare files by", "select", value=core.COMPARE[0], options=core.COMPARE),
        Input("extras", "Files only in the backup", "select", value=core.EXTRAS[1], options=core.EXTRAS),
        Input("skip", "Skip files matching", value="Thumbs.db; desktop.ini; ~$*; *.tmp"),
        Input("action", "Action", "select", value=ACTIONS[0], options=ACTIONS),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
