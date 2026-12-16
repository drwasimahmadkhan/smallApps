"""Sort files in a folder into subfolders by type (Images, Documents, ...)."""
from __future__ import annotations

import os
import shutil
import stat
from pathlib import Path

from smallapps_win.spec import fail

TYPES = {
    "Images": {".jpg", ".jpeg", ".jfif", ".png", ".gif", ".bmp", ".webp", ".heic", ".heif", ".avif", ".tif", ".tiff",
               ".svg", ".ico", ".raw", ".dng", ".cr2", ".cr3", ".nef", ".arw", ".orf", ".rw2", ".psd"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".3gp", ".mpg", ".mpeg", ".vob"},
    "Audio": {".mp3", ".wav", ".aac", ".flac", ".ogg", ".m4a", ".wma", ".opus", ".aiff", ".mid", ".midi", ".amr"},
    "Documents": {".pdf", ".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".epub", ".mobi", ".xps", ".pages"},
    "Spreadsheets": {".xls", ".xlsx", ".xlsm", ".ods", ".csv", ".tsv", ".numbers"},
    "Presentations": {".ppt", ".pptx", ".odp", ".key"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".iso", ".cab"},
    "Programs": {".exe", ".msi", ".bat", ".cmd", ".apk", ".appx", ".msix"},
    "Code": {".py", ".js", ".ts", ".html", ".css", ".java", ".c", ".cpp", ".cs", ".php", ".json", ".xml", ".sql", ".sh"},
    "Fonts": {".ttf", ".otf", ".woff", ".woff2"},
}
OTHER = "Other"
# Downloads still in progress and system files are never moved.
SKIP_EXT = {".crdownload", ".part", ".partial", ".download", ".tmp", ".opdownload", ".!ut", ".!qb", ".aria2",
            ".crswap"}
SKIP_NAMES = {"desktop.ini", "thumbs.db", ".ds_store"}


def skipped(p: Path) -> bool:
    """Files that must stay where they are: links, unfinished downloads, Windows system files and the
    "~$name.docx" lock files Office keeps beside an open document (moving one confuses Office)."""
    name = p.name.lower()
    if name in SKIP_NAMES or p.suffix.lower() in SKIP_EXT or name.startswith("~$"):
        return True
    try:
        st = os.lstat(p)
    except OSError:
        return True
    if not stat.S_ISREG(st.st_mode) or getattr(st, "st_reparse_tag", 0):
        return True  # a symlink, junction or other reparse point, or not a regular file
    return bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_SYSTEM)  # Windows only; 0 elsewhere


def category(path: Path) -> str:
    ext = path.suffix.lower()
    for name, exts in TYPES.items():
        if ext in exts:
            return name
    return OTHER


def unique_target(folder: Path, name: str) -> Path:
    target = folder / name
    stem, suffix, i = Path(name).stem, Path(name).suffix, 2
    while target.exists():
        target = folder / f"{stem} ({i}){suffix}"
        i += 1
    return target


def plan(folder: Path, include_other: bool = True) -> list[tuple[Path, str]]:
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    out = []
    for p in sorted(folder.iterdir(), key=lambda x: x.name.lower()):
        if skipped(p):
            continue
        cat = category(p)
        if cat == OTHER and not include_other:
            continue
        out.append((p, cat))
    return out


def apply(folder: Path, moves: list[tuple[Path, str]]) -> tuple[int, list[str]]:
    """Move the files; returns (moved, names that could not be moved). Never overwrites."""
    moved, failed = 0, []
    for p, cat in moves:
        dest_dir = folder / cat
        try:
            if dest_dir.exists() and not dest_dir.is_dir():
                raise OSError(f"{cat} exists as a file")
            dest_dir.mkdir(exist_ok=True)
            shutil.move(str(p), str(unique_target(dest_dir, p.name)))
            moved += 1
        except OSError:
            failed.append(p.name)
    return moved, failed
