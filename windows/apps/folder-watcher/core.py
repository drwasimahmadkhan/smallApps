"""Folder Watcher core: notice files that were added, changed, removed or renamed in a folder, and log them.

How it works: the app takes a "snapshot" of the folder (every file's size and last-change time) and keeps it
in a small file next to the log (<log name>.snapshot.json). Each check compares the folder with the last
snapshot:
- Added: a file that was not there before.
- Changed: the same file with a different size or last-change time.
- Removed: a file that is no longer there.
- Renamed or moved: a file that disappeared while a new one with exactly the same size and last-change
  time appeared (Windows keeps the last-change time when a file is renamed or moved inside a drive).
Every change found is added to the log, a CSV file the user chooses (Time, Event, File, Size, Details), which
Excel can open. The log is only ever added to. Links and Windows junctions are not followed.
"""
from __future__ import annotations

import csv
import fnmatch
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from smallapps_win.files import WalkStats, csv_safe_cell, walk_files
from smallapps_win.spec import fail, number

MAX_FILES = 200_000
MAX_MINUTES = 12 * 60
MIN_INTERVAL, MAX_INTERVAL = 2, 3600
MAX_PATTERNS = 50
LOG_COLUMNS = ["Time", "Event", "File", "Size (bytes)", "Details"]
ADDED, CHANGED, REMOVED, RENAMED, STARTED = "Added", "Changed", "Removed", "Renamed or moved", "Started watching"
ORDER = {RENAMED: 0, ADDED: 1, CHANGED: 2, REMOVED: 3, STARTED: 4}
DEFAULT_IGNORE = "~$*; *.tmp; Thumbs.db; desktop.ini"


@dataclass
class Event:
    time: str
    kind: str
    file: str
    size: int | None
    details: str = ""

    def row(self) -> list:
        return [self.time, self.kind, self.file, "" if self.size is None else self.size, self.details]


@dataclass
class Outcome:
    events: list[Event] = field(default_factory=list)
    files_now: int = 0
    baseline: str = ""          # why a new snapshot was started ('' when an earlier one was compared)
    checks: int = 0
    stats: WalkStats = field(default_factory=WalkStats)


def stamp(t: datetime) -> str:
    return t.strftime("%Y-%m-%d %H:%M:%S")


# ---------- settings ----------

def need_folder(value) -> Path:
    v = str(value or "").strip().strip('"')
    if not v:
        fail("Choose the folder to watch.")
    p = Path(v)
    if not p.is_dir():
        fail(f"Folder not found: {p}")
    return p


def log_path(value) -> Path:
    v = str(value or "").strip().strip('"')
    if not v:
        fail("Choose the log file (a .csv file; type a new name to start a new log).")
    p = Path(v)
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the log a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a log file.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def state_path(log: Path) -> Path:
    return log.with_name(log.stem + ".snapshot.json")


def patterns(text) -> list[str]:
    """'~$*; *.tmp' -> ['~$*', '*.tmp']. Names only (matched without regard to capitals)."""
    out = [p.strip() for p in str(text or "").replace("\n", ";").replace(",", ";").split(";") if p.strip()]
    if len(out) > MAX_PATTERNS:
        fail(f"Give at most {MAX_PATTERNS} name patterns to ignore.")
    for p in out:
        if "/" in p or "\\" in p:
            fail(f'"{p}" is not a file name pattern. Give names only, like *.tmp or ~$*.')
        if len(p) > 100:
            fail("A name pattern to ignore is too long (at most 100 characters).")
    return out


def watch_times(minutes, interval) -> tuple[float, int]:
    m = number(minutes if str(minutes).strip() else "0", "Keep watching for (minutes)", minimum=0, maximum=MAX_MINUTES)
    s = number(interval if str(interval).strip() else "10", "Check every (seconds)", integer=True,
               minimum=MIN_INTERVAL, maximum=MAX_INTERVAL)
    return m, int(s)


# ---------- snapshots and comparing ----------

def _ignored(name: str, pats: list[str]) -> bool:
    low = name.lower()
    return any(fnmatch.fnmatchcase(low, p.lower()) for p in pats)


def _norm(p) -> str:
    return os.path.normcase(os.path.abspath(str(p)))


def snapshot(folder: Path, recursive: bool = True, ignore: list[str] = (), skip: tuple = (),
             stats: WalkStats | None = None) -> dict[str, list[int]]:
    """{relative path: [size, last-change time in ns]} of every file (links and junctions are not followed)."""
    if not folder.is_dir():
        fail(f"The folder {folder} is no longer there (removed, renamed or its drive was unplugged). "
             "Changes found before this are in the log.")
    skip_keys = {_norm(p) for p in skip}
    snap: dict[str, list[int]] = {}
    for p in walk_files(folder, recursive, stats=stats):
        if _ignored(p.name, list(ignore)) or (skip_keys and _norm(p) in skip_keys):
            continue
        try:
            st = os.stat(p, follow_symlinks=False)
        except OSError:  # removed while we looked
            continue
        snap[str(p.relative_to(folder))] = [int(st.st_size), int(st.st_mtime_ns)]
        if len(snap) > MAX_FILES:
            fail(f"The folder has more than {MAX_FILES:,} files. Choose a smaller folder or untick subfolders.")
    return snap


def compare(old: dict, new: dict, when: str) -> list[Event]:
    """What changed from the old snapshot to the new one (renames are paired by size and last-change time)."""
    added = sorted(set(new) - set(old), key=str.lower)
    removed = sorted(set(old) - set(new), key=str.lower)
    events: list[Event] = []
    by_sig: dict[tuple, list[str]] = {}
    for r in removed:
        by_sig.setdefault(tuple(old[r]), []).append(r)
    added_per_sig: dict[tuple, int] = {}
    for a in added:
        added_per_sig[tuple(new[a])] = added_per_sig.get(tuple(new[a]), 0) + 1
    gone = set(removed)
    for a in added:
        sig = tuple(new[a])
        cands = by_sig.get(sig, [])
        if len(cands) == 1 and added_per_sig[sig] == 1:  # only a one-to-one match is called a rename
            r = cands.pop()
            gone.discard(r)
            events.append(Event(when, RENAMED, a, new[a][0], f"was {r}"))
        else:
            events.append(Event(when, ADDED, a, new[a][0]))
    for r in sorted(gone, key=str.lower):
        events.append(Event(when, REMOVED, r, old[r][0]))
    for f in sorted(set(old) & set(new), key=str.lower):
        if list(old[f]) != list(new[f]):
            before, after = old[f][0], new[f][0]
            if before != after:
                d = after - before
                details = f"size {before:,} -> {after:,} bytes ({'+' if d > 0 else ''}{d:,})"
            else:
                details = "same size, saved again"
            events.append(Event(when, CHANGED, f, after, details))
    events.sort(key=lambda e: (ORDER[e.kind], e.file.lower()))
    return events


# ---------- the snapshot file and the log ----------

def load_state(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
        return None
    files = data["files"]
    if not all(isinstance(v, list) and len(v) == 2 and all(isinstance(x, int) for x in v) for v in files.values()):
        return None
    return data


def save_state(path: Path, folder: Path, recursive: bool, ignore: list[str], snap: dict, when: str) -> None:
    data = {"folder": _norm(folder), "recursive": bool(recursive), "ignore": sorted(p.lower() for p in ignore),
            "taken": when, "files": snap}
    tmp = path.with_name(path.name + ".part")
    try:
        tmp.write_text(json.dumps(data), encoding="utf-8")
        os.replace(tmp, path)  # the app's own snapshot file: replacing it is its job
    except OSError as e:
        fail(f"Cannot save the snapshot file {path} ({e.strerror or e}). Choose another folder for the log.")


def check_log_header(log: Path) -> bool:
    """True when the log already exists with our header; refuses a CSV that is something else."""
    if not log.exists() or log.stat().st_size == 0:
        return False
    try:
        with open(log, newline="", encoding="utf-8-sig") as f:
            first = next(csv.reader(f), [])
    except (OSError, UnicodeDecodeError, csv.Error):
        fail(f"Cannot read {log.name}. Choose another log file.")
    if [c.strip() for c in first] != LOG_COLUMNS:
        fail(f"{log.name} is not a Folder Watcher log (its first row is not {', '.join(LOG_COLUMNS)}). "
             "Choose a new file name so nothing in it is mixed up.")
    return True


def append_log(log: Path, events: list[Event]) -> None:
    """Add rows to the log; if writing fails half-way, the file is put back as it was."""
    if not events:
        return
    has_header = check_log_header(log)
    size = log.stat().st_size if log.exists() else 0
    try:
        with open(log, "a", newline="", encoding="utf-8-sig" if size == 0 else "utf-8") as f:
            w = csv.writer(f)
            if not has_header:
                w.writerow(LOG_COLUMNS)
            for e in events:
                w.writerow([csv_safe_cell(c) for c in e.row()])
    except OSError as e:
        try:
            with open(log, "r+b") as f:
                f.truncate(size)
        except OSError:
            pass
        fail(f"Cannot add to the log {log} ({e.strerror or e}). Close it if it is open in Excel and try again.")


# ---------- one run ----------

def run(folder: Path, log: Path, recursive: bool, ignore: list[str], minutes: float, interval: int,
        now: Callable[[], datetime], sleep: Callable[[float], None]) -> Outcome:
    """Compare with the last snapshot (or start one), then keep checking every `interval` seconds for
    `minutes`. Each check's changes go into the log at once, so the log is complete even if the window is
    closed during a long watch."""
    state_file = state_path(log)
    skip = (log, state_file, state_file.with_name(state_file.name + ".part"), log.with_name("~$" + log.name))
    out = Outcome()
    check_log_header(log)  # refuse a wrong CSV before anything is written
    snap = snapshot(folder, recursive, ignore, skip, out.stats)
    t = stamp(now())
    old = load_state(state_file)
    same = (old is not None and old.get("folder") == _norm(folder) and old.get("recursive") == bool(recursive)
            and old.get("ignore") == sorted(p.lower() for p in ignore))
    if same:
        out.events += compare(old["files"], snap, t)
        out.checks = 1
    else:
        out.baseline = ("First check: the folder's files were noted. Changes are reported from the next check on."
                        if old is None else
                        "The folder or the options changed since the last check, so a new snapshot was started.")
        out.events.append(Event(t, STARTED, str(folder), None, f"{len(snap):,} files noted"))
    append_log(log, out.events)
    save_state(state_file, folder, recursive, ignore, snap, t)
    rounds = int(minutes * 60 // interval)
    for _ in range(rounds):
        sleep(interval)
        new = snapshot(folder, recursive, ignore, skip, WalkStats())
        t = stamp(now())
        ev = compare(snap, new, t)
        append_log(log, ev)
        save_state(state_file, folder, recursive, ignore, new, t)
        out.events += ev
        out.checks += 1
        snap = new
    out.files_now = len(snap)
    return out


def counts(events: list[Event]) -> dict[str, int]:
    c = {ADDED: 0, CHANGED: 0, REMOVED: 0, RENAMED: 0}
    for e in events:
        if e.kind in c:
            c[e.kind] += 1
    return c
