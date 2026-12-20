"""Log File Viewer core: stream a log of any size once, keep the last N lines that pass the filters."""
from __future__ import annotations

import codecs
import re
from collections import deque
from pathlib import Path

from smallapps_win.spec import fail

LEVEL_WORDS = {
    "FATAL": 5, "CRITICAL": 5, "CRIT": 5, "EMERG": 5, "ALERT": 5,
    "ERROR": 4, "ERR": 4, "SEVERE": 4,
    "WARNING": 3, "WARN": 3,
    "INFO": 2, "INFORMATION": 2, "NOTICE": 2,
    "DEBUG": 1, "TRACE": 1, "VERBOSE": 1,
}
LEVEL_NAME = {5: "CRITICAL", 4: "ERROR", 3: "WARNING", 2: "INFO", 1: "DEBUG", 0: ""}
LEVEL_RE = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(sorted(LEVEL_WORDS, key=len, reverse=True)) + r")(?![A-Za-z0-9_])", re.I)
HEAD = 100          # a level word is looked for near the start of a line, where log formats put it
SHOW_CHARS = 1000   # longer lines are cut in the table
MINIMUM = {"All lines": 0, "Debug and above": 1, "Info and above": 2, "Warnings and errors": 3, "Errors only": 4}
CONTINUATION = re.compile(r"[ \t]|Traceback |Caused by|\tat |---")


def level_of(line: str) -> int:
    m = LEVEL_RE.search(line, 0, HEAD)
    return LEVEL_WORDS[m.group(1).upper()] if m else 0


def make_filter(text: str, regex: bool, match_case: bool, label: str):
    """A function line -> bool, or None when the box is blank."""
    t = text or ""
    if not t.strip():
        return None
    if len(t) > 1000:
        fail(f"{label} is too long (at most 1,000 characters).")
    flags = 0 if match_case else re.IGNORECASE
    try:
        pat = re.compile(t if regex else re.escape(t.strip()), flags)
    except re.error as e:
        fail(f"{label} is not a valid regular expression: {e}")
    if pat.search(""):
        fail(f"{label} matches empty text, so it would match every line. Make it more specific.")
    return lambda line: pat.search(line) is not None


def lines_of(path: Path):
    """Yield text lines (without the line break) of a UTF-8, ANSI or UTF-16 log, one at a time."""
    with open(path, "rb") as f:
        head = f.read(4)
    if head.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        with open(path, "r", encoding="utf-16", errors="replace", newline="") as f:
            for line in f:
                yield line.rstrip("\r\n")
        return
    with open(path, "rb") as f:
        first = True
        for raw in f:
            if first:
                raw, first = (raw[3:] if raw.startswith(codecs.BOM_UTF8) else raw), False
            raw = raw.rstrip(b"\r\n")
            try:
                yield raw.decode("utf-8")
            except UnicodeDecodeError:
                yield raw.decode("cp1252", errors="replace")


def scan(path: Path, last: int, minimum: int = 0, include=None, exclude=None) -> dict:
    """Read the whole log once. A line with no level word that looks like part of the entry above (indented,
    or a stack trace line) takes that entry's level, so an error's stack trace is kept with it."""
    if not path.is_file():
        fail(f"File not found: {path}")
    kept: deque = deque(maxlen=last)
    total = matched = 0
    counts = {k: 0 for k in LEVEL_NAME}
    current = 0
    try:
        for no, line in enumerate(lines_of(path), 1):
            total = no
            lvl = level_of(line)
            if lvl:
                current = lvl
            elif line and CONTINUATION.match(line):
                lvl = current
            else:
                current = 0
            counts[lvl] += 1
            if lvl < minimum:
                continue
            if include and not include(line):
                continue
            if exclude and exclude(line):
                continue
            matched += 1
            kept.append((no, LEVEL_NAME[lvl], line if len(line) <= SHOW_CHARS else line[:SHOW_CHARS] + " …"))
    except OSError as e:
        fail(f"Could not read {path.name}: {e.strerror or e}")
    return {"rows": list(kept), "total": total, "matched": matched, "counts": counts}
