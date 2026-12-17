"""Backup Scheduler — plan and run folder backups."""
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.files import WalkStats
from smallapps_win.spec import Input, Result, fail, human_size


def launch() -> tuple[list[str], str | None]:
    """How Task Scheduler starts this app: the .exe, or Python with this file (and the shared code's folder)."""
    if getattr(sys, "frozen", False):
        return [sys.executable], None
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    here = Path(__file__).resolve()
    return [str(pyw if pyw.exists() else exe), str(here)], str(here.parent.parent.parent / "shared")


def schtasks(args: list[str]) -> tuple[int, str]:
    if os.name != "nt":
        fail("Scheduled tasks are a Windows feature; this works on Windows only. 'Show the schedule command' "
             "shows what would be set up.")
    try:
        done = subprocess.run(args, capture_output=True, timeout=30,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        fail(f"Task Scheduler could not be reached ({e}).")
    out = (done.stdout or b"") + (done.stderr or b"")
    try:
        text = out.decode("oem")
    except (LookupError, UnicodeDecodeError):
        text = out.decode("cp437", errors="replace")
    return done.returncode, " ".join(text.split())


def compute(v: dict, now: datetime | None = None, run_task=schtasks) -> Result:
    now = now or datetime.now()
    action = v.get("action") or core.PREVIEW
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    fmt = v.get("format") or core.FOLDER
    if fmt not in core.FORMATS:
        fail("Choose a folder copy or a zip file.")
    src, dest = core.folders(v.get("source"), v.get("dest"))
    keep = core.keep_count(v.get("keep", "0"))
    prune = bool(v.get("delete_old")) and keep > 0
    notes, text = [], None
    stats = WalkStats()
    n, total = core.plan(src, dest, stats)
    free = shutil.disk_usage(dest).free
    items = [("Files to back up", f"{n:,}"), ("Their size", human_size(total)),
             ("Free space on the backup drive", human_size(free))]
    if action == core.BACKUP:
        if fmt == core.FOLDER and total > free:
            fail(f"The backup needs {human_size(total)} but the backup drive has {human_size(free)} free.")
        done = core.run_backup(src, dest, fmt, now)
        core.write_log(dest, now, src, done)
        items = [("Backup made", done.path.name), ("Files copied", f"{done.files:,}"),
                 ("Size", human_size(done.size)), ("Problems", str(len(done.failed)))]
        notes.append(f"Saved in {dest}; '{core.LOG}' there lists every backup.")
        if done.failed:
            notes.append("Files that could not be copied (often open in another program) are listed below.")
        if prune:
            own, other = core.own_backups(src, dest)
            gone, bad = core.prune(own, keep)
            if gone:
                notes.append(f"Deleted {gone} older backup(s), keeping the newest {keep}.")
            if bad:
                notes.append(f"{bad} older backup(s) could not be deleted.")
            if other:
                notes.append(f"{other} backup(s) with this folder's name are not listed in '{core.LOG}' as made "
                             "from this folder, so they were left alone.")
        rows = [[f, why] for f, why in done.failed]
        return Result(items=items, columns=["File not copied", "Why"], rows=rows, note=" ".join(notes))
    if action in (core.SHOW_TASK, core.CREATE_TASK):
        task = core.task_name(v.get("task"), src)
        sched = core.schedule_args(v.get("schedule") or core.DAILY, v.get("at", "21:00"), v.get("day") or "")
        cmd_text = core.runner_text(*launch_parts(src, dest, fmt, keep if prune else 0))
        cmd_file = dest / f"{task}.cmd"
        args = core.schtasks_args(task, cmd_file, sched)
        if action == core.CREATE_TASK:
            cmd_file = core.write_runner(dest, task, cmd_text)
            args = core.schtasks_args(task, cmd_file, sched)
            code, said = run_task(args)
            if code != 0:
                fail(f"Task Scheduler did not create the task: {said or 'no reason given'} "
                     "(a task with this name may already exist; choose another name or delete it in Task "
                     "Scheduler).")
            notes.append(f'Task "{task}" created. It runs while you are signed in to Windows; see or remove it in '
                         "Task Scheduler. The task can be changed there too.")
        else:
            notes.append("Nothing was set up. Choose 'Create the scheduled task' to do it.")
        items.append(("Task name", task))
        text = (f"Task Scheduler command:\n{core.shown(args)}\n\nIt runs {cmd_file.name}, saved in the backup "
                f"folder:\n{cmd_text}")
    backups = core.existing(src, dest)
    items.append(("Backups already there", str(len(backups))))
    if action == core.PREVIEW:
        if fmt == core.FOLDER and total > free:
            notes.append("Not enough free space for a folder copy; try a zip file or another drive.")
        notes.append("Nothing was copied.")
        own, other = core.own_backups(src, dest)
        if keep and len(own) > keep:
            notes.append(f"{len(own) - keep} backup(s) are older than the newest {keep}"
                         + (" and would be deleted after the next backup." if prune else "."))
        if other:
            notes.append(f"{other} backup(s) with this folder's name are not in '{core.LOG}' as made from this "
                         "folder; they are never deleted.")
    if stats.links:
        notes.append(f"{stats.links} link(s) or junction(s) inside are not followed and not backed up.")
    rows = [[p.name, "zip" if p.suffix.lower() == ".zip" else "folder"] for p in backups]
    return Result(items=items, text=text, columns=["Existing backup", "Kind"], rows=rows, note=" ".join(notes))


def launch_parts(src, dest, fmt, keep):
    exe, pythonpath = launch()
    return exe, core.run_args(src, dest, fmt, keep), pythonpath


def confirm(v: dict):
    a = v.get("action")
    if a == core.CREATE_TASK:
        return ("Create a Windows scheduled task that backs up this folder on the chosen schedule? A small .cmd "
                "file is saved in the backup folder for it.")
    if a == core.BACKUP and v.get("delete_old") and str(v.get("keep", "")).strip() not in ("", "0"):
        return (f"Back up now and then delete backups older than the newest {str(v.get('keep')).strip()}? "
                "Deleted backups cannot be brought back.")
    return None


SPEC = {
    "slug": "backup-scheduler",
    "name": "Backup Scheduler",
    "tagline": "Plan and run folder backups",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.PREVIEW, options=core.ACTIONS),
        Input("source", "Folder to back up", "folder"),
        Input("dest", "Keep backups in", "folder", help="Best on another drive or a USB disk"),
        Input("format", "Backup as", "select", value=core.ZIP, options=core.FORMATS,
              help="A zip is smaller and one file; a folder copy opens like the original"),
        Input("keep", "Backups to keep", value="7", help="0 = keep all"),
        Input("delete_old", "Delete older backups after each backup", "check", value=False),
        Input("schedule", "Run", "select", value=core.DAILY, options=core.SCHEDULES),
        Input("at", "At (24-hour time)", value="21:00", help="For every day, every week and every hour (start)"),
        Input("day", "Day (for every week)", "select", value="Friday", options=core.DAYS),
        Input("task", "Task name (optional)", help="Empty = smallApps backup - <folder name>"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    if "--run" in sys.argv:  # started by Task Scheduler: back up without a window
        code, _msg = core.cli(sys.argv[1:], datetime.now())
        sys.exit(code)
    from smallapps_win.gui import run

    run(SPEC)
