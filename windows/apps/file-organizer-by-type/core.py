"""Sort files in a folder into subfolders by type (Images, Documents, ...)."""
from __future__ import annotations

import shutil
from pathlib import Path

from smallapps_win.spec import fail

TYPES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".heic", ".tif", ".tiff", ".svg", ".ico", ".raw"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".3gp"},
    "Audio": {".mp3", ".wav", ".aac", ".flac", ".ogg", ".m4a", ".wma", ".opus"},
    "Documents": {".pdf", ".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".epub"},
    "Spreadsheets": {".xls", ".xlsx", ".ods", ".csv"},
    "Presentations": {".ppt", ".pptx", ".odp", ".key"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"},
    "Programs": {".exe", ".msi", ".bat", ".cmd", ".apk", ".appx", ".msix"},
    "Code": {".py", ".js", ".ts", ".html", ".css", ".java", ".c", ".cpp", ".cs", ".php", ".json", ".xml", ".sql", ".sh"},
    "Fonts": {".ttf", ".otf", ".woff", ".woff2"},
}
OTHER = "Other"


def category(path: Path) -> str:
    ext = path.suffix.lower()
    for name, exts in TYPES.items():
        if ext in exts:
            return name
    return OTHER


def unique_target(folder: Path, name: str) -> Path:
    target = folder / name
    stem, suffix, i = Path(name).stem, Path(name).suffix, 1
    while target.exists():
        target = folder / f"{stem} ({i}){suffix}"
        i += 1
    return target


def plan(folder: Path, include_other: bool = True) -> list[tuple[Path, str]]:
    if not folder.is_dir():
        fail("Choose a folder that exists.")
    out = []
    for p in sorted(folder.iterdir(), key=lambda x: x.name.lower()):
        if not p.is_file() or p.name.lower() in {"desktop.ini", "thumbs.db"}:
            continue
        cat = category(p)
        if cat == OTHER and not include_other:
            continue
        out.append((p, cat))
    return out


def apply(folder: Path, moves: list[tuple[Path, str]]) -> int:
    for p, cat in moves:
        dest_dir = folder / cat
        dest_dir.mkdir(exist_ok=True)
        shutil.move(str(p), str(unique_target(dest_dir, p.name)))
    return len(moves)
