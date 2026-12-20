"""Filename Cleaner core: make file names safe for Windows, the web and USB sticks, with undo."""
from __future__ import annotations

import csv
import os
import re
import unicodedata
from pathlib import Path

from smallapps_win.spec import fail

LOG = "filename-cleaner-log.csv"
SPACES = {"Underscore (_)": "_", "Dash (-)": "-", "Keep spaces": " ", "Remove spaces": ""}
LEVELS = ["Windows-illegal only", "Also web-unsafe characters"]
WINDOWS_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
WEB_BAD = re.compile(r"[#%&{}$!'@+=`~^\[\];,]")
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
MAX_NAME = 255
TEMP = ".~cleaning~"


def clean_part(text: str, space: str, web: bool, ascii_only: bool) -> str:
    """Clean a name without its extension."""
    t = unicodedata.normalize("NFC", text)
    if ascii_only:  # café -> cafe; letters with no plain form (Urdu, emoji) are dropped
        t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    t = WINDOWS_BAD.sub(" ", t)
    if web:
        t = WEB_BAD.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip(" .")
    if space != " ":
        # 'a - b' -> 'a-b' and 'a__b' -> 'a_b': a dash or underscore already there wins over a new separator
        t = re.sub(r" *([_\-])[ _\-]*", r"\1", t)
        t = t.replace(" ", space)
    return t.strip(" .")


def clean_name(name: str, space: str = "_", web: bool = False, ascii_only: bool = False, lower: bool = False) -> str:
    """'My  Report: final?.PDF' -> 'My_Report_final.PDF'. The extension keeps its dot; never returns ''."""
    dot = "." if name.startswith(".") and name.strip(". ") else ""  # keep hidden names like .env hidden
    stem, ext = os.path.splitext(name[len(dot):].lstrip(".") if dot else name)
    stem = dot + clean_part(stem, space, web, ascii_only)
    ext = re.sub(r"[^\w]", "", clean_part(ext, "", web, ascii_only))
    ext = "." + ext if ext else ""
    if lower:
        stem, ext = stem.lower(), ext.lower()
    if not stem.strip("."):
        stem = dot + "file"
    if stem.split(".")[0].upper() in RESERVED:
        stem += "_"
    if len(stem) + len(ext) > MAX_NAME:
        stem = stem[: MAX_NAME - len(ext)].rstrip(" ._-")
    return stem + ext


def list_files(folder: Path, recursive: bool) -> list[Path]:
    out: list[Path] = []
    if recursive:
        for dirpath, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if not (Path(dirpath) / d).is_symlink()]
            out += [Path(dirpath) / f for f in files]
    else:
        out = list(folder.iterdir())
    return sorted((p for p in out if p.is_file() and not p.is_symlink() and p.name != LOG
                   and not p.name.startswith(TEMP)), key=lambda p: str(p).casefold())


def plan(folder: Path, recursive: bool, space: str, web: bool, ascii_only: bool, lower: bool) -> list[tuple[Path, str]]:
    """(file, new name) for files whose name changes. Clashes get ' _2', '_3'... so nothing is overwritten."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    files = list_files(folder, recursive)
    rows: list[tuple[Path, str]] = []
    by_dir: dict[Path, set[str]] = {}
    for p in files:
        new = clean_name(p.name, space, web, ascii_only, lower)
        if new == p.name:
            continue
        rows.append((p, new))
    changing = {p for p, _ in rows}
    for d in {p.parent for p, _ in rows}:
        # names that will still be there: everything in the folder except the files being renamed
        by_dir[d] = {q.name.casefold() for q in d.iterdir() if q not in changing}
    out = []
    for p, new in rows:
        taken = by_dir[p.parent]
        final = new
        if final.casefold() in taken and final.casefold() != p.name.casefold():
            stem, ext = os.path.splitext(new)
            sep = space if space else "_"
            n = 2
            while f"{stem}{sep}{n}{ext}".casefold() in taken:
                n += 1
            final = f"{stem}{sep}{n}{ext}"
        taken.add(final.casefold())
        out.append((p, final))
    return out


def apply(folder: Path, rows: list[tuple[Path, str]], log: bool = True) -> tuple[int, list[str]]:
    """Rename through temporary names (so case-only changes work on Windows). Never overwrites.

    Returns (renamed, failures); writes a log for undo."""
    temps, failed = [], []
    for i, (p, new) in enumerate(rows):
        tmp = p.with_name(f"{TEMP}{i}~{p.name}"[:MAX_NAME])
        try:
            p.rename(tmp)
            temps.append((tmp, p, p.with_name(new)))
        except OSError as e:
            failed.append(f"{p.name}: {e.strerror or e}")
    done = []
    for tmp, old, target in temps:
        try:
            if target.exists():
                raise FileExistsError(f"{target.name} already exists")
            tmp.rename(target)
            done.append((old, target))
        except OSError as e:
            try:
                tmp.rename(old)
            except OSError:
                pass
            failed.append(f"{old.name}: {e.strerror or e}")
    if log and done:
        with open(folder / LOG, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["old", "new"])
            for old, new in done:
                w.writerow([os.path.relpath(old, folder), os.path.relpath(new, folder)])
    return len(done), failed


def undo(folder: Path) -> tuple[int, list[str]]:
    path = folder / LOG
    if not path.exists():
        fail("No Filename Cleaner log found in this folder.")
    try:
        with open(path, newline="", encoding="utf-8") as f:
            pairs = [(r["old"], r["new"]) for r in csv.DictReader(f)]
    except (KeyError, csv.Error, UnicodeDecodeError, OSError):
        fail(f"{LOG} is not a log from this app.")
    root = os.path.normcase(str(folder.resolve())).rstrip(os.sep) + os.sep
    rows = []
    for old, new in pairs:
        src, dst = folder / new, folder / old
        for q in (src, dst):
            if not os.path.normcase(str(q.resolve())).startswith(root):
                fail(f"{LOG} points outside this folder; it was not made by this app.")
        if src.is_file() and src.parent == dst.parent:
            rows.append((src, dst.name))
    n, failed = apply(folder, rows, log=False)
    if not failed:
        path.unlink()
    return n, failed
