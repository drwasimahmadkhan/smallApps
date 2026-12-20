"""Backup Scheduler core: back a folder up as a dated copy or zip, keep the newest N, and build the Windows
Task Scheduler command that runs the same backup on a schedule.

A backup is named after the folder and the time it started, e.g. "Documents 2026-12-17 2105" (a folder) or
"Documents 2026-12-17 2105.zip". It is written under a ".part" name first and only gets its real name once
every file is in, so a half-done backup never looks complete. Links and junctions inside the source are not
followed. Each run adds a line to "backup log.csv" in the backup folder. Old backups are deleted only when
the user ticks that option, and only ones that log lists as made from this very source folder (so D:\\Docs and
E:\\Docs backed up to one drive never delete each other's backups).

Scheduling uses Windows' own Task Scheduler (schtasks.exe). The app writes a small .cmd file into the backup
folder that runs this app with --run and the chosen settings, and schtasks runs that file on the schedule.
The task runs while the user is signed in.
"""
from __future__ import annotations

import csv
import errno
import os
import re
import shutil
import stat
import sys
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from smallapps_win.files import (WalkStats, csv_safe_cell, is_link, is_write_error, move_no_replace,
                                 remove_partial, unique_path, walk_files, write_error_message)
from smallapps_win.spec import InputError, fail, number

PREVIEW, BACKUP, SHOW_TASK, CREATE_TASK = ("Plan: count files, copy nothing", "Back up now",
                                          "Show the schedule command", "Create the scheduled task")
ACTIONS = [PREVIEW, BACKUP, SHOW_TASK, CREATE_TASK]
FOLDER, ZIP = "Folder copy", "Zip file"
FORMATS = [FOLDER, ZIP]
DAILY, WEEKLY, HOURLY, LOGON = "Every day", "Every week", "Every hour", "When I sign in to Windows"
SCHEDULES = [DAILY, WEEKLY, HOURLY, LOGON]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
LOG = "backup log.csv"
LOG_COLUMNS = ["Time", "Source", "Backup", "Files", "Size (bytes)", "Problems"]
MAX_KEEP = 1000
MAX_TR = 261          # schtasks /TR takes at most 261 characters
BAD_TASK_CHARS = set('\\/:*?"<>|') | {chr(i) for i in range(32)}


@dataclass
class Done:
    path: Path
    files: int = 0
    size: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)


def _norm(p) -> str:
    return os.path.normcase(os.path.abspath(str(p))).rstrip("\\/")


def _inside(a: Path, b: Path) -> bool:
    """a is b or inside b."""
    na, nb = _norm(a), _norm(b)
    return na == nb or na.startswith(nb + os.sep)


def folders(source_value, dest_value) -> tuple[Path, Path]:
    s = str(source_value or "").strip().strip('"')
    d = str(dest_value or "").strip().strip('"')
    if not s:
        fail("Choose the folder to back up.")
    if not d:
        fail("Choose where to keep the backups (another drive is best).")
    src, dest = Path(s).absolute(), Path(d).absolute()  # the scheduled task runs from another folder
    if not src.is_dir():
        fail(f"Folder not found: {src}")
    if not dest.is_dir():
        fail(f"Backup folder not found: {dest}. Plug in the drive or make the folder first.")
    if _inside(dest, src):
        fail("The backup folder cannot be inside the folder being backed up (each backup would copy the last).")
    if _inside(src, dest):
        fail("The folder to back up cannot be inside the backup folder.")
    return src, dest


def base_name(src: Path) -> str:
    if src.name:
        return src.name
    drive = (src.drive or str(src)).rstrip(":\\/")
    return f"Drive {drive}" if drive else "Backup"


def backup_name(src: Path, now: datetime, fmt: str) -> str:
    return f"{base_name(src)} {now:%Y-%m-%d %H%M}" + (".zip" if fmt == ZIP else "")


def keep_count(value) -> int:
    return int(number(str(value).strip() or "0", "Backups to keep", integer=True, minimum=0, maximum=MAX_KEEP))


def plan(src: Path, dest: Path, stats: WalkStats) -> tuple[int, int]:
    """(file count, total bytes) of what a backup would copy."""
    n = total = 0
    for p in walk_files(src, True, skip=[dest], stats=stats):
        try:
            total += os.stat(p, follow_symlinks=False).st_size
            n += 1
        except OSError:
            stats.unreadable += 1
    return n, total


def existing(src: Path, dest: Path) -> list[Path]:
    """Backups of this source in dest, newest first (names this app makes only; links are never counted)."""
    pat = re.compile(re.escape(base_name(src)) + r" (\d{4}-\d{2}-\d{2} \d{4})(?: \((\d+)\))?(\.zip)?",
                     re.IGNORECASE)
    found = []
    for e in os.scandir(dest):
        m = pat.fullmatch(e.name)
        if not m or is_link(e.path):
            continue
        ok = e.is_file(follow_symlinks=False) if m.group(3) else e.is_dir(follow_symlinks=False)
        if ok:
            found.append((m.group(1), int(m.group(2) or 1), Path(e.path)))
    found.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [p for _, _, p in found]


def logged_for(src: Path, dest: Path) -> set[str]:
    """Names (case-folded) of the backups that the log in dest says were made from this very source folder.
    Two sources with the same folder name (D:\\Docs and E:\\Docs) make backups with the same names, so only
    the log tells them apart; a backup the log does not list is never deleted."""
    log = dest / LOG
    try:
        text = log.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return set()
    want, names = _norm(src), set()
    for row in csv.reader(text.splitlines()):
        if len(row) < 3 or row[:3] == LOG_COLUMNS[:3]:
            continue
        source, name = (_unguard(c) for c in row[1:3])
        if source.strip() and _norm(source.strip()) == want:
            names.add(name.strip().casefold())
    return names


def _unguard(cell: str) -> str:
    """Undo csv_safe_cell's leading ' (written so Excel never runs a cell as a formula)."""
    return cell[1:] if cell[:1] == "'" and cell[1:2] in ("=", "+", "-", "@", "\t", "\r") else cell


def own_backups(src: Path, dest: Path) -> tuple[list[Path], int]:
    """(backups of this source that the log confirms, newest first; how many with the name were left out)."""
    named, logged = existing(src, dest), logged_for(src, dest)
    own = [p for p in named if p.name.casefold() in logged]
    return own, len(named) - len(own)


def _clear_read_only(func, path, _exc) -> None:
    """rmtree helper: Windows refuses to delete read-only files (copy2 keeps a source's read-only flag)."""
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        func(path)
    except OSError:
        pass


def remove_tree(path: Path) -> None:
    """Delete a backup folder, read-only files included; raises OSError if something is left."""
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_clear_read_only)
    else:
        shutil.rmtree(path, onerror=_clear_read_only)
    if os.path.lexists(path):
        raise OSError(errno.ENOTEMPTY, "could not delete everything", str(path))


def _disk_full(e: OSError) -> bool:
    return e.errno == errno.ENOSPC or getattr(e, "winerror", None) in (39, 112)


def run_backup(src: Path, dest: Path, fmt: str, now: datetime) -> Done:
    if fmt not in FORMATS:
        fail("Choose a folder copy or a zip file.")
    final = unique_path(dest / backup_name(src, now, fmt))
    work = unique_path(final.with_name(final.name + ".part"))
    done = Done(final)
    stats = WalkStats()
    files = list(walk_files(src, True, skip=[dest], stats=stats))
    try:
        if fmt == FOLDER:
            work.mkdir()
            for f in files:
                rel = f.relative_to(src)
                target = work / rel
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, target)
                except OSError as e:
                    if _disk_full(e):
                        raise
                    remove_partial(target)  # a half-copied file must not look like a good copy
                    done.failed.append((str(rel), e.strerror or str(e)))
                    continue
                done.files += 1
                done.size += target.stat().st_size
            if os.path.lexists(final):
                final = done.path = unique_path(final)
            os.rename(work, final)
        else:
            with zipfile.ZipFile(work, "w", zipfile.ZIP_DEFLATED, allowZip64=True, strict_timestamps=False) as z:
                for f in files:
                    rel = f.relative_to(src)
                    try:
                        z.write(f, rel.as_posix())
                    except OSError as e:
                        if _disk_full(e):
                            raise
                        done.failed.append((str(rel), e.strerror or str(e)))
                        continue
                    done.files += 1
                    done.size += f.stat().st_size
            try:
                move_no_replace(work, final)
            except FileExistsError:
                final = done.path = unique_path(final)
                move_no_replace(work, final)
    except OSError as e:
        if fmt == FOLDER:
            try:
                remove_tree(work)
            except OSError:
                pass
        else:
            remove_partial(work)
        if is_write_error(e):
            fail(write_error_message(final, e) + " The unfinished backup was removed.")
        raise
    if stats.unreadable:
        done.failed.append(("(some folders)", f"{stats.unreadable} could not be read"))
    return done


def prune(backups: list[Path], keep: int) -> tuple[int, int]:
    """Delete backups beyond the newest `keep` (0 = none). Returns (deleted, could not delete)."""
    gone = bad = 0
    if keep <= 0:
        return 0, 0
    for p in backups[keep:]:
        try:
            if is_link(p):
                continue  # never delete through a link or junction
            if p.is_dir():
                remove_tree(p)
            else:
                remove_partial(p)  # clears a read-only flag if needed
                if p.exists():
                    raise OSError(errno.EACCES, "could not delete", str(p))
            gone += 1
        except OSError:
            bad += 1
    return gone, bad


def write_log(dest: Path, when: datetime, src: Path, done: Done) -> None:
    log = dest / LOG
    new = not log.exists() or log.stat().st_size == 0
    size = 0 if new else log.stat().st_size
    problems = "; ".join(f"{f}: {why}" for f, why in done.failed[:20])
    row = [when.strftime("%Y-%m-%d %H:%M"), str(src), done.path.name, done.files, done.size, problems]
    try:
        with open(log, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(LOG_COLUMNS)
            w.writerow([csv_safe_cell(c) for c in row])
    except OSError:
        try:
            with open(log, "r+b") as f:
                f.truncate(size)
        except OSError:
            pass  # the backup itself is complete; only its log line is missing


# ---------- scheduling ----------

def task_name(value, src: Path) -> str:
    t = " ".join(str(value or "").split()) or f"smallApps backup - {base_name(src)}"
    if any(c in BAD_TASK_CHARS for c in t):
        fail('The task name cannot contain \\ / : * ? " < > |')
    if len(t) > 200:
        fail("The task name is too long (at most 200 characters).")
    return t


def clock(value) -> str:
    m = re.fullmatch(r"\s*(\d{1,2})[:.](\d{2})\s*", str(value or ""))
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        fail("Enter the time as hours:minutes on the 24-hour clock, like 21:00 or 08:30.")
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def schedule_args(schedule: str, at: str, day: str) -> list[str]:
    if schedule == DAILY:
        return ["/SC", "DAILY", "/ST", clock(at)]
    if schedule == WEEKLY:
        if day not in DAYS:
            fail("Choose the day of the week.")
        return ["/SC", "WEEKLY", "/D", day[:3].upper(), "/ST", clock(at)]
    if schedule == HOURLY:
        return ["/SC", "HOURLY", "/ST", clock(at)]
    if schedule == LOGON:
        return ["/SC", "ONLOGON"]
    fail("Choose when the backup should run.")


def _cmd_quote(s: str) -> str:
    return '"' + str(s).replace("%", "%%") + '"'  # in a .cmd file % starts a variable; "%%" is a plain %


def run_args(src: Path, dest: Path, fmt: str, keep: int) -> list[str]:
    return ["--run", "--source", str(src), "--dest", str(dest), "--format", "zip" if fmt == ZIP else "folder",
            "--keep", str(keep)]


def runner_text(launch: list[str], args: list[str], pythonpath: str | None = None) -> str:
    """The .cmd file Task Scheduler runs. UTF-8 (chcp 65001) so folder names in any language work."""
    lines = ["@echo off", "chcp 65001 >nul"]
    if pythonpath:
        lines.append('set "PYTHONPATH=' + pythonpath.replace("%", "%%") + '"')
    lines.append(" ".join([_cmd_quote(x) for x in launch] + [a if a.startswith("--") else _cmd_quote(a)
                                                              for a in args]))
    return "\r\n".join(lines) + "\r\n"


def schtasks_args(task: str, cmd_file: Path, sched: list[str]) -> list[str]:
    tr = f'"{cmd_file}"'
    if len(tr) > MAX_TR:
        fail(f"The path of the task file is {len(tr)} characters; Task Scheduler takes at most {MAX_TR}. "
             "Choose a backup folder with a shorter path.")
    return ["schtasks", "/Create", "/TN", task, "/TR", tr, *sched]  # no /F: an existing task is never replaced


def shown(args: list[str]) -> str:
    """The command as it would be typed in Command Prompt."""
    return " ".join(a if a and not any(c in a for c in ' "&') else '"' + a.replace('"', '\\"') + '"' for a in args)


def write_runner(dest: Path, task: str, text: str) -> Path:
    """Save the .cmd file in the backup folder; an identical existing file is reused, nothing is replaced."""
    path = dest / f"{task}.cmd"
    if path.exists():
        try:
            if path.read_text(encoding="utf-8") == text:
                return path
        except (OSError, UnicodeDecodeError):
            pass
        path = unique_path(path)
    try:
        with open(path, "x", encoding="utf-8", newline="") as f:
            f.write(text)
    except OSError as e:
        fail(write_error_message(path, e))
    return path


# ---------- the scheduled run (no window) ----------

def cli(argv: list[str], now: datetime) -> tuple[int, str]:
    """Run a backup from the command line: --run --source S --dest D --format folder|zip --keep N."""
    opts = {"--source": "", "--dest": "", "--format": "folder", "--keep": "0"}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--run":
            i += 1
            continue
        if a not in opts or i + 1 >= len(argv):
            return 2, f"unknown or incomplete option: {a}"
        opts[a] = argv[i + 1]
        i += 2
    try:
        src, dest = folders(opts["--source"], opts["--dest"])
        if opts["--format"] not in ("folder", "zip"):
            fail("--format must be folder or zip")
        keep = keep_count(opts["--keep"])
        done = run_backup(src, dest, ZIP if opts["--format"] == "zip" else FOLDER, now)
        write_log(dest, now, src, done)
        prune(own_backups(src, dest)[0], keep)
    except InputError as e:
        return 1, str(e)
    return (0 if not done.failed else 3), f"{done.path.name}: {done.files} files, {len(done.failed)} problems"
