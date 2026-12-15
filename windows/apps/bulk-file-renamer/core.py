"""Bulk File Renamer core: plan renames, check conflicts, apply with an undo log."""
from __future__ import annotations

import csv
import re
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import fail

INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def list_files(folder: Path, pattern: str = "*") -> list[Path]:
    if not folder.is_dir():
        fail("Choose a folder that exists.")
    return sorted((p for p in folder.glob(pattern or "*") if p.is_file()), key=lambda p: p.name.lower())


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
    if not name or name in (".", ".."):
        return "empty name"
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
    temps = []
    for i, (p, nn) in enumerate(todo):
        tmp = p.with_name(f".~renaming~{i}~{p.name}")
        p.rename(tmp)
        temps.append((tmp, p.with_name(nn), p))
    for tmp, final, _ in temps:
        tmp.rename(final)
    if log_path and temps:
        with open(log_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["old", "new"])
            for _, final, old in temps:
                w.writerow([old.name, final.name])
    return len(temps)


def undo(folder: Path, log_path: Path) -> int:
    with open(log_path, newline="", encoding="utf-8") as f:
        pairs = [(r["old"], r["new"]) for r in csv.DictReader(f)]
    rows = [(folder / new, old, "") for old, new in pairs if (folder / new).exists()]
    return apply(rows)
