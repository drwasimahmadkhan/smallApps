"""File Type Statistics core: count files and bytes per extension (or per type group) under a folder."""
from __future__ import annotations

import os
import stat
from pathlib import Path

from smallapps_win.spec import fail

GROUPS = {
    "Images": {".jpg", ".jpeg", ".jfif", ".png", ".gif", ".bmp", ".webp", ".heic", ".heif", ".avif", ".tif", ".tiff",
               ".svg", ".ico", ".raw", ".dng", ".cr2", ".cr3", ".nef", ".arw", ".psd"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".3gp", ".mpg", ".mpeg", ".vob", ".ts"},
    "Audio": {".mp3", ".wav", ".aac", ".flac", ".ogg", ".m4a", ".wma", ".opus", ".aiff", ".mid", ".amr"},
    "Documents": {".pdf", ".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".epub", ".xps", ".pages"},
    "Spreadsheets": {".xls", ".xlsx", ".xlsm", ".ods", ".csv", ".tsv"},
    "Presentations": {".ppt", ".pptx", ".odp", ".key"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".iso", ".cab"},
    "Programs": {".exe", ".msi", ".bat", ".cmd", ".apk", ".appx", ".msix", ".dll", ".sys"},
    "Code": {".py", ".js", ".ts", ".html", ".css", ".java", ".c", ".cpp", ".h", ".cs", ".php", ".json", ".xml",
             ".sql", ".sh", ".kt"},  # .ts is counted as video: on a home PC it is far more often a TV recording
}
NO_EXT = "(no extension)"
OTHER = "Other"
MAX_FILES = 5_000_000



def is_link(path) -> bool:
    """A symlink or a Windows junction. These are never followed, so a scan cannot leave the chosen
    folder or loop (os.walk only skips symlinks; it walks into junctions)."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT

def extension(name: str) -> str:
    """'.JPG' -> '.jpg'; 'README' -> '(no extension)'; '.gitignore' (dot file) -> '(no extension)'."""
    stem, dot, ext = name.rpartition(".")
    if not dot or not stem.strip(".") or not ext or " " in ext or len(ext) > 12:
        return NO_EXT
    return "." + ext.lower()


def group_of(ext: str) -> str:
    for g, exts in GROUPS.items():
        if ext in exts:
            return g
    return OTHER


def scan(folder: Path, recursive: bool = True, hidden: bool = True) -> tuple[dict, int]:
    """{extension: [files, bytes, largest bytes, largest path]} and the count of unreadable items."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    stats: dict[str, list] = {}
    skipped = files = 0
    stack = [folder]
    while stack:
        cur = stack.pop()
        try:
            it = os.scandir(cur)
        except OSError:
            skipped += 1
            continue
        with it:
            for e in it:
                try:
                    if is_link(e.path) or (not hidden and _hidden(e)):
                        continue
                    if e.is_dir(follow_symlinks=False):
                        if recursive:
                            stack.append(Path(e.path))
                        continue
                    size = e.stat(follow_symlinks=False).st_size
                except OSError:
                    skipped += 1
                    continue
                s = stats.setdefault(extension(e.name), [0, 0, -1, ""])
                s[0] += 1
                s[1] += size
                if size > s[2]:
                    s[2], s[3] = size, e.path
                files += 1
                if files > MAX_FILES:
                    fail(f"More than {MAX_FILES:,} files. Choose a smaller folder.")
    return stats, skipped


def _hidden(e: os.DirEntry) -> bool:
    if e.name.startswith("."):
        return True
    attrs = getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0)
    return bool(attrs & 0x2)  # FILE_ATTRIBUTE_HIDDEN (Windows only)


def by_group(stats: dict) -> dict:
    out: dict[str, list] = {}
    for ext, (n, size, big, path) in stats.items():
        g = out.setdefault(group_of(ext), [0, 0, -1, ""])
        g[0] += n
        g[1] += size
        if big > g[2]:
            g[2], g[3] = big, path
    return out


def ordered(stats: dict, by: str) -> list[tuple[str, list]]:
    if by == "File count":
        return sorted(stats.items(), key=lambda kv: (-kv[1][0], -kv[1][1], kv[0]))
    if by == "Name":
        return sorted(stats.items(), key=lambda kv: kv[0])
    return sorted(stats.items(), key=lambda kv: (-kv[1][1], -kv[1][0], kv[0]))
