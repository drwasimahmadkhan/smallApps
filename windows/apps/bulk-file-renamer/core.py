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


TOKEN = re.compile(r"\{(n)(?::(\d{1,3}))?\}|\{(name|date|ext)\}")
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

    def token(m: re.Match) -> str:
        if m.group(1) == "n":
            return str(index).zfill(int(m.group(2)) if m.group(2) else 0)
        return {"name": stem, "date": mdate, "ext": ext.lstrip(".")}[m.group(3)]

    # one pass over the template, so a name that itself contains "{date}" or "{n}" is copied as it is
    out = TOKEN.sub(token, template or "{name}")
    if case == "lower":
        out = out.lower()
    elif case == "upper":
        out = out.upper()
    elif case == "title":
        out = title_case(out)
    if "{ext}" not in (template or ""):
        out += ext.lower() if case == "lower" else ext
    return out.strip()


def title_case(text: str) -> str:
    """Capital letter at the start of each word. str.title() would make "ali's cv" into "Ali'S Cv"."""
    return re.sub(r"(?<![\w'’])\w", lambda m: m.group().upper(), text.lower())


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
        try:
            with open(log_path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["old", "new"])
                for _, final, old in temps:
                    w.writerow([old.name, final.name])
        except OSError as e:
            fail(f"The {len(temps)} files were renamed, but the undo log could not be saved ({e.strerror or e}).")
    return len(temps)


def is_own_log(log_path: Path) -> bool:
    """True when the file starts with this app's undo-log header (so it may be replaced by a new log)."""
    try:
        with open(log_path, encoding="utf-8", newline="") as f:
            return f.readline().strip() == "old,new"
    except (OSError, UnicodeDecodeError):
        return False


def undo(folder: Path, log_path: Path) -> tuple[int, list[str]]:
    """Rename the files back. Returns (files restored, names in the log that are no longer in the folder)."""
    try:
        with open(log_path, newline="", encoding="utf-8") as f:
            pairs = [(r["old"], r["new"]) for r in csv.DictReader(f)]
    except (KeyError, csv.Error, UnicodeDecodeError, OSError):
        fail(f"{log_path.name} is not a rename log from this app.")
    rows, missing = [], []
    for old, new in pairs:
        if check_name(new) or check_name(old):  # an edited log must not move files in or out of the folder
            fail(f"{log_path.name} has a name that is not a plain file name, so nothing was undone.")
        if (folder / new).is_file():
            rows.append((folder / new, old, check_name(old) or ""))
        else:
            missing.append(new)
    return apply(rows), missing
