"""Regex Tester core: run a Python regular expression over text files and list every match with its place."""
from __future__ import annotations

import bisect
import codecs
import re
from pathlib import Path

from smallapps_win.spec import fail

MAX_FILE_MB = 20
MAX_FILES = 500
SHOW = 200  # characters of a match shown in the table


def decode(data: bytes) -> str | None:
    """Text of a file (UTF-8, UTF-16 with BOM, or old ANSI), or None if it looks binary. Line breaks become \\n."""
    if data.startswith(codecs.BOM_UTF8):
        text = data[3:].decode("utf-8", errors="replace")
    elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        text = data.decode("utf-16", errors="replace")
    elif b"\0" in data[:8192]:
        return None
    else:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def compile_pattern(text: str, ignore_case: bool, multiline: bool, dotall: bool, verbose: bool = False) -> re.Pattern:
    if not text:
        fail("Enter a regular expression to test.")
    if len(text) > 5000:
        fail("The pattern is too long (at most 5,000 characters).")
    flags = (re.IGNORECASE if ignore_case else 0) | (re.MULTILINE if multiline else 0) | \
            (re.DOTALL if dotall else 0) | (re.VERBOSE if verbose else 0)
    try:
        return re.compile(text, flags)
    except re.error as e:
        where = f" at position {e.pos + 1}" if e.pos is not None else ""
        fail(f"The pattern is not a valid regular expression: {e.msg}{where}.")
    except (OverflowError, RecursionError):
        fail("The pattern is too large or nested too deeply.")


def check_replacement(pat: re.Pattern, repl: str) -> None:
    """Refuse a replacement Python cannot use: a bad escape, or a group the pattern does not have."""
    try:
        pat.sub(repl, "")  # the template is checked even when nothing matches
    except (re.error, IndexError) as e:
        msg = getattr(e, "msg", str(e))
        fail(f"The replacement is not valid: {msg}. Use \\1 or \\g<name> for groups and \\\\ for a backslash.")


def show(s: str) -> str:
    s = s.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t")
    return s if len(s) <= SHOW else s[:SHOW] + " …"


def matches(pat: re.Pattern, text: str, limit: int, repl: str | None = None) -> tuple[list[list], int, int]:
    """([line, column, match, groups, replacement] for the first `limit` matches, total matches, lines with a
    match). Lines and columns start at 1; a match that spans lines is counted on the line where it starts."""
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    rows, total, lines = [], 0, set()
    names = {v: k for k, v in pat.groupindex.items()}
    for m in pat.finditer(text):
        total += 1
        line = bisect.bisect_right(starts, m.start())
        lines.add(line)
        if len(rows) >= limit:
            continue
        col = m.start() - starts[line - 1] + 1
        groups = "; ".join(f"{names.get(i, i)}={show(g) if g is not None else '(none)'}"
                           for i, g in enumerate(m.groups(), 1))
        row = [line, col, show(m.group(0)) if m.group(0) else "(empty match)", groups]
        if repl is not None:
            row.append(show(m.expand(repl)))
        rows.append(row)
    return rows, total, len(lines)


def read_file(path: Path) -> str | None:
    if not path.is_file():
        fail(f"File not found: {path}")
    size = path.stat().st_size
    if size > MAX_FILE_MB * 1024 * 1024:
        fail(f"{path.name} is {size / 1024 / 1024:,.0f} MB; files up to {MAX_FILE_MB} MB can be tested.")
    try:
        return decode(path.read_bytes())
    except OSError as e:
        fail(f"Could not read {path.name}: {e.strerror or e}")
