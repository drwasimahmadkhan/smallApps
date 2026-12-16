"""File Search by Content core: find lines containing a word or phrase in text files."""
from __future__ import annotations

import codecs
import os
import re
import stat as stat_mod
from pathlib import Path

from smallapps_win.spec import fail

SKIP_DIRS = {".git", "node_modules", "__pycache__", "$recycle.bin", "system volume information"}
MAX_LINE_SHOWN = 200
SNIFF = 8192
NEWLINE = re.compile(r"\r\n|\r|\n")  # what editors count as a new line (not form feeds etc.)


def parse_types(text: str) -> set[str]:
    out = set()
    for part in re.split(r"[\s,;]+", text or ""):
        part = part.strip().lstrip("*").lstrip(".").lower()
        if not part:
            continue
        if not re.fullmatch(r"[a-z0-9_\-]{1,15}", part):
            fail(f'"{part}" is not a file type. Use extensions like txt, csv, log.')
        out.add("." + part)
    return out


def make_pattern(text: str, match_case: bool, whole_word: bool, regex: bool) -> re.Pattern:
    if not text or not text.strip():
        fail("Enter the text to search for.")
    if len(text) > 1000:
        fail("The search text is too long (at most 1,000 characters).")
    src = text if regex else re.escape(text)
    if whole_word:
        src = rf"(?<!\w)(?:{src})(?!\w)"
    try:
        pat = re.compile(src, 0 if match_case else re.IGNORECASE)
    except re.error as e:
        fail(f"The search is not a valid regular expression: {e}")
    if pat.search(""):
        fail("That pattern matches empty text, so it would match every line. Make it more specific.")
    return pat


def decode(data: bytes) -> str | None:
    """Text of a file, or None if it looks binary. Handles UTF-8 (with or without BOM), UTF-16 (what Windows
    Notepad calls 'Unicode') and falls back to Windows-1252 for old ANSI files."""
    if data.startswith(codecs.BOM_UTF8):
        return data[3:].decode("utf-8", errors="replace")
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", errors="replace")
    if b"\0" in data[:SNIFF]:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    # Not clean UTF-8. Old ANSI (Windows-1252) text almost never forms valid multi-byte UTF-8 letters, so if
    # some are there this is a UTF-8 file with a few damaged bytes: keep its Urdu/accented text readable.
    loose = data.decode("utf-8", errors="replace")
    if any(ord(ch) > 0x7F and ch != "\ufffd" for ch in loose):
        return loose
    return data.decode("cp1252", errors="replace")


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    """A symlink or a Windows junction. DirEntry.is_symlink() is False for a junction, so checking only that
    walked into junctions: files outside the folder were searched, and a junction loop repeated forever."""
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)
    except OSError:
        return True
    return stat_mod.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT


def walk(folder: Path, recursive: bool):
    stack = [folder]
    while stack:
        here = stack.pop()
        try:
            entries = sorted(os.scandir(here), key=lambda e: e.name.lower())
        except OSError:
            yield None
            continue
        subdirs = []
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                yield None
                continue
            if stat_mod.S_ISDIR(st.st_mode):
                if recursive and not is_link(e.path, st) and e.name.lower() not in SKIP_DIRS:
                    subdirs.append(Path(e.path))
            elif stat_mod.S_ISREG(st.st_mode):
                yield Path(e.path), st.st_size
        stack.extend(reversed(subdirs))


def search(folder: Path, pattern: re.Pattern, types: set[str] | None = None, recursive: bool = True,
           max_bytes: int = 20 * 1024 * 1024, max_hits: int = 5000) -> dict:
    """Search every text file. Returns hits [(path, line number, line text, matches on the line)] and counts."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    hits: list[tuple[Path, int, str, int]] = []
    files_hit: dict[Path, int] = {}
    searched = skipped_binary = skipped_big = errors = total_matches = lines = 0
    truncated = False
    for item in walk(folder, recursive):
        if item is None:
            errors += 1
            continue
        path, size = item
        if types and path.suffix.lower() not in types:
            continue
        if size > max_bytes:
            skipped_big += 1
            continue
        try:
            text = decode(path.read_bytes())
        except OSError:
            errors += 1
            continue
        if text is None:
            skipped_binary += 1
            continue
        searched += 1
        for no, line in enumerate(NEWLINE.split(text), 1):
            n = sum(1 for _ in pattern.finditer(line))
            if not n:
                continue
            total_matches += n
            lines += 1
            files_hit[path] = files_hit.get(path, 0) + n
            if len(hits) < max_hits:
                hits.append((path, no, shorten(line, pattern), n))
            else:
                truncated = True
    return {"hits": hits, "files": files_hit, "searched": searched, "binary": skipped_binary, "big": skipped_big,
            "errors": errors, "matches": total_matches, "lines": lines, "truncated": truncated}


def shorten(line: str, pattern: re.Pattern, width: int = MAX_LINE_SHOWN) -> str:
    """The line without its indent; long lines are cut around the first match so the match stays visible."""
    line = line.strip().replace("\t", " ")
    if len(line) <= width:
        return line
    m = pattern.search(line)
    start = max(0, (m.start() if m else 0) - width // 3)
    piece = line[start:start + width]
    return ("…" if start else "") + piece + ("…" if start + width < len(line) else "")
