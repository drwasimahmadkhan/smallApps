"""File Extension Changer core: plan extension changes, apply them safely, undo them."""
from __future__ import annotations

import csv
import os
import re
from pathlib import Path

from smallapps_win.spec import fail

LOG = "extension-changes-log.csv"
NONE = "none"  # stands for files that have no extension
EXT_RE = re.compile(r"[A-Za-z0-9_\-+~]{1,20}(\.[A-Za-z0-9_\-+~]{1,20})?")
MAX_FILES = 100_000


def parse_ext(text: str, label: str) -> str:
    """'.JPG' -> '.JPG', 'tar.gz' -> '.tar.gz', 'none' -> ''. Keeps the case the user typed."""
    t = (text or "").strip().lstrip("*").lstrip(".")
    if t.lower() == NONE:
        return ""
    if not t:
        fail(f"Enter the {label}, for example jpg (or 'none' for no extension).")
    if not EXT_RE.fullmatch(t):
        fail(f'"{text.strip()}" is not a valid extension for {label}. Use letters and numbers, like jpg or txt.')
    return "." + t


def parse_from(text: str) -> list[str]:
    """'jpeg, JPG; none' -> ['.jpeg', '.jpg', '']: extensions to change, compared without case."""
    parts = [p for p in re.split(r"[\s,;]+", text or "") if p.strip()]
    if not parts:
        fail("Enter the extensions to change, for example jpeg, JPG (or 'none' for files with no extension).")
    out = []
    for p in parts:
        e = parse_ext(p, "extension to change").lower()
        if e not in out:
            out.append(e)
    return out


def current_ext(path: Path, wanted: list[str]) -> str | None:
    """The part of the name that matches one of the wanted extensions (longest first), or None."""
    name = path.name.lower()
    for e in sorted(wanted, key=len, reverse=True):
        if e == "":
            if "." not in name:  # hidden names like .gitignore are left alone
                return ""
        elif name.endswith(e) and len(name) > len(e):
            return path.name[-len(e):]
    return None


def list_files(folder: Path, recursive: bool) -> list[Path]:
    out = []
    if recursive:
        for dirpath, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if not (Path(dirpath) / d).is_symlink()]
            out += [Path(dirpath) / f for f in files]
    else:
        out = [p for p in folder.iterdir() if p.is_file()]
    out = [p for p in out if p.is_file() and not p.is_symlink() and p.name != LOG and not p.name.startswith(".~ext~")]
    if len(out) > MAX_FILES:
        fail(f"The folder has more than {MAX_FILES:,} files. Choose a smaller folder.")
    return sorted(out, key=lambda p: str(p).lower())


def plan(folder: Path, from_text: str, to_text: str, recursive: bool = False) -> list[tuple[Path, str, str]]:
    """(file, new name, problem or '') for every file whose extension is in the list."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    wanted = parse_from(from_text)
    new_ext = parse_ext(to_text, "new extension")
    rows, taken = [], {}
    names: dict[Path, set[str]] = {}

    def in_folder(d: Path) -> set[str]:
        """Names already in a folder, compared without case as Windows does."""
        if d not in names:
            names[d] = {n.lower() for n in os.listdir(d)}
        return names[d]

    for p in list_files(folder, recursive):
        old = current_ext(p, wanted)
        if old is None:
            continue
        stem = p.name[: len(p.name) - len(old)] if old else p.name
        nn = stem + new_ext
        target = str(p.with_name(nn)).lower()
        if nn == p.name:
            problem = "unchanged"
        elif len(nn) > 255:
            problem = "new name too long"
        elif target in taken:
            problem = f"skipped: {taken[target]} gets the same new name"
        elif nn.lower() != p.name.lower() and nn.lower() in in_folder(p.parent):
            problem = f"skipped: {nn} already exists"
        else:
            problem = ""
            taken[target] = p.name
        rows.append((p, nn, problem))
    return rows


def apply(folder: Path, rows: list[tuple[Path, str, str]], log: bool = True) -> tuple[int, list[str]]:
    """Rename the files without a problem. Never overwrites. Returns (renamed, failures).

    Each file goes through a temporary name, so a case-only change (.JPG -> .jpg) also works on Windows."""
    done: list[tuple[Path, Path]] = []
    failed: list[str] = []
    for i, (p, nn, problem) in enumerate(rows):
        if problem:
            continue
        target = p.with_name(nn)
        try:
            if target.exists() and not _same_file(target, p):
                failed.append(f"{p.name}: {nn} already exists")
                continue
            tmp = p.with_name(f".~ext~{i}~{p.name}")
            p.rename(tmp)
            try:
                tmp.rename(target)
            except OSError:
                tmp.rename(p)
                raise
            done.append((p, target))
        except OSError as e:
            failed.append(f"{p.name}: {e.strerror or e}")
    if log and done:
        path = folder / LOG
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["old", "new"])
            for old, new in done:
                w.writerow([os.path.relpath(old, folder), os.path.relpath(new, folder)])
    return len(done), failed


def _same_file(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def undo(folder: Path) -> tuple[int, list[str]]:
    """Put back the names saved in the log by the last change. Never overwrites."""
    path = folder / LOG
    if not path.exists():
        fail("No extension change log found in this folder.")
    try:
        with open(path, newline="", encoding="utf-8") as f:
            pairs = [(r["old"], r["new"]) for r in csv.DictReader(f)]
    except (KeyError, csv.Error, UnicodeDecodeError, OSError):
        fail(f"{LOG} is not a log from this app.")
    root = os.path.normcase(str(folder.resolve())).rstrip(os.sep) + os.sep
    rows = []
    for old, new in pairs:
        src, dst = folder / new, folder / old
        for q in (src, dst):  # a log must never point outside the folder
            if not os.path.normcase(str(q.resolve())).startswith(root):
                fail(f"{LOG} points outside this folder; it was not made by this app.")
        if src.is_file() and src.parent == dst.parent:
            rows.append((src, dst.name, ""))
    n, failed = apply(folder, rows, log=False)
    if not failed:
        path.unlink()
    return n, failed
