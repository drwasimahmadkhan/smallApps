"""Bulk File Renamer core: plan renames, check conflicts, apply with an undo log."""
from __future__ import annotations

import csv
import fnmatch
import re
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import fail

INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


LOG = "rename-log.csv"
MAX_NAME = 255


def list_files(folder: Path, pattern: str = "*") -> list[Path]:
    """Files directly in the folder whose name matches any of the ';'-separated patterns (case-insensitive)."""
    if not folder.is_dir():
        fail("Choose a folder that exists.")
    pats = [x.strip().lower() for x in re.split(r"[;,]", pattern or "*") if x.strip()] or ["*"]
    if any("/" in x or "\\" in x for x in pats):
        fail("The file pattern matches names only, for example *.jpg (no folders).")
    return sorted((p for p in folder.iterdir()
                   if p.is_file() and p.name != LOG and not p.name.startswith(".~renaming~")
                   and any(fnmatch.fnmatchcase(p.name.lower(), x) for x in pats)),
                  key=lambda p: p.name.lower())


def new_name(path: Path, index: int, template: str, find: str, replace: str, case: str, use_regex: bool) -> str:
    """Template tokens: {name} original stem, {n} counter, {n:3} zero-padded, {ext}, {date} modified date."""
    stem, ext = path.stem, path.suffix
    if find:
        if use_regex:
            try:
                stem = re.sub(find, replace, stem)
            except re.error as e:
                fail(f"The find pattern is not a valid regular expression: {e}")
        else:
            stem = stem.replace(find, replace)
    mdate = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d")

    def counter(m: re.Match) -> str:
        width = int(m.group(1)) if m.group(1) else 0
        return str(index).zfill(width)

    out = re.sub(r"\{n(?::(\d+))?\}", counter, template or "{name}")
    out = out.replace("{name}", stem).replace("{date}", mdate).replace("{ext}", ext.lstrip("."))
    if case == "lower":
        out = out.lower()
    elif case == "upper":
        out = out.upper()
    elif case == "title":
        out = out.title()
    if "{ext}" not in (template or ""):
        out += ext.lower() if case == "lower" else ext
    return out.strip()


def check_name(name: str) -> str | None:
    if not name or name in (".", "..") or not name.strip(". "):
        return "empty name"
    if len(name) > MAX_NAME:
        return f"longer than {MAX_NAME} characters"
    if INVALID.search(name):
        return "contains a character Windows does not allow"
    if name.rstrip(". ") != name:
        return "ends with a dot or space"
    if name.split(".")[0].upper() in RESERVED:
        return "is a reserved Windows name"
    return None


def plan(folder: Path, pattern: str, template: str, start: int, find: str, replace: str,
         case: str, use_regex: bool) -> list[tuple[Path, str, str]]:
    """Return (old path, new name, problem or '') for every file."""
    files = list_files(folder, pattern)
    rows, targets = [], {}
    for i, p in enumerate(files):
        nn = new_name(p, start + i, template, find, replace, case, use_regex)
        problem = check_name(nn) or ""
        key = nn.lower()  # Windows file names are case-insensitive
        if not problem and key in targets:
            problem = f"same new name as {targets[key]}"
        targets.setdefault(key, p.name)
        rows.append((p, nn, problem))
    existing = {p.name.lower() for p in folder.iterdir()}
    renamed_away = {p.name.lower() for p, nn, _ in rows if nn.lower() != p.name.lower()}
    for idx, (p, nn, problem) in enumerate(rows):
        if not problem and nn.lower() != p.name.lower() and nn.lower() in existing and nn.lower() not in renamed_away:
            rows[idx] = (p, nn, "a file with this name already exists")
    return rows


def apply(rows: list[tuple[Path, str, str]], log_path: Path | None = None) -> int:
    """Rename via temporary names so swaps (a->b, b->a) work. Writes an undo log."""
    todo = [(p, nn) for p, nn, problem in rows if not problem and p.name != nn]
    if any(problem for _, _, problem in rows):
        fail("Fix the problems shown in the preview first.")
    moving = {str(p).lower() for p, _ in todo}
    for p, nn in todo:
        if not p.exists():
            fail(f"{p.name} is no longer in the folder. Preview again.")
        target = p.with_name(nn)
        if target.exists() and str(target).lower() not in moving and nn.lower() != p.name.lower():
            fail(f"{nn} already exists. Preview again.")
    temps, done = [], []
    try:
        for i, (p, nn) in enumerate(todo):
            tmp = p.with_name(f".~renaming~{i}~{p.name}")
            p.rename(tmp)
            temps.append((tmp, p.with_name(nn), p))
        for tmp, final, old in temps:
            tmp.rename(final)
            done.append((tmp, final, old))
    except OSError as e:
        # Put every file back under its old name so nothing is left half-renamed.
        for tmp, final, old in temps:
            src = final if any(t is tmp for t, _, _ in done) else tmp
            try:
                if src.exists():
                    src.rename(old)
            except OSError:
                pass
        fail(f"Renaming stopped ({e.strerror or e}); all files were put back under their old names.")
    if log_path and temps:
        with open(log_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["old", "new"])
            for _, final, old in temps:
                w.writerow([old.name, final.name])
    return len(temps)


def undo(folder: Path, log_path: Path) -> int:
    try:
        with open(log_path, newline="", encoding="utf-8") as f:
            pairs = [(r["old"], r["new"]) for r in csv.DictReader(f)]
    except (KeyError, csv.Error, UnicodeDecodeError, OSError):
        fail(f"{log_path.name} is not a rename log from this app.")
    rows = []
    for old, new in pairs:
        if (folder / new).is_file():
            rows.append((folder / new, old, check_name(old) or ""))
    return apply(rows)
