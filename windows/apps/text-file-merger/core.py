"""Text File Merger core: read text files in any common encoding and join them into one UTF-8 file."""
from __future__ import annotations

import fnmatch
import os
import stat
import re
from pathlib import Path

from smallapps_win.spec import fail

MAX_FILE = 200 * 1024 * 1024        # one input file
MAX_TOTAL = 1024 * 1024 * 1024      # all input files together
MAX_FILES = 20000
ORDERS = ["Name (1, 2, 10)", "Date modified (oldest first)", "As listed"]
SEPARATORS = ["Nothing (next line)", "Blank line", "File name header", "Line of dashes"]
EOLS = {"Windows (CRLF)": "\r\n", "Unix (LF)": "\n"}
EOL_RE = re.compile(r"\r\n|\r|\n")



def is_link(path) -> bool:
    """A symlink or a Windows junction. These are never followed, so a scan cannot leave the chosen
    folder or loop (os.walk only skips symlinks; it walks into junctions)."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT

def decode(data: bytes) -> tuple[str, str] | None:
    """(text, encoding name), or None for a binary (non-text) file."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", errors="replace"), "UTF-8 (BOM)"
    if data.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):  # check before UTF-16: same first bytes
        try:
            return data.decode("utf-32"), "UTF-32"
        except UnicodeDecodeError:
            return None
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16"), "UTF-16"
        except UnicodeDecodeError:
            return None
    if b"\0" in data[:8192]:
        return None
    try:
        return data.decode("utf-8"), "UTF-8"
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp1252"), "Windows-1252"
    except UnicodeDecodeError:  # bytes cp1252 leaves undefined: Latin-1 maps every byte
        return data.decode("latin-1"), "Latin-1"


def natural_key(name: str):
    """'file2' sorts before 'file10'."""
    return [int(t) if t.isdigit() else t.casefold() for t in re.split(r"(\d+)", name)]


def patterns(text: str) -> list[str]:
    pats = [p.strip().lower() for p in re.split(r"[;,]", text or "*") if p.strip()] or ["*"]
    if any("/" in p or "\\" in p for p in pats):
        fail("The file pattern matches names only, for example *.txt (no folders).")
    return pats


def collect(folder: Path, pattern: str, recursive: bool, exclude: Path | None = None) -> list[Path]:
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    pats = patterns(pattern)
    skip = os.path.normcase(str(exclude.resolve())) if exclude else None
    found = []
    walker = os.walk(folder) if recursive else [(str(folder), [], [e.name for e in os.scandir(folder) if e.is_file()])]
    for dirpath, dirs, files in walker:
        dirs[:] = sorted((d for d in dirs if not is_link(Path(dirpath) / d)), key=natural_key)
        for name in files:
            p = Path(dirpath) / name
            if p.is_symlink() or not any(fnmatch.fnmatchcase(name.lower(), x) for x in pats):
                continue
            if skip and os.path.normcase(str(p.resolve())) == skip:
                continue
            found.append(p)
            if len(found) > MAX_FILES:
                fail(f"More than {MAX_FILES:,} files match. Choose a smaller folder or a narrower pattern.")
    return found


def order(paths: list[Path], how: str, root: Path | None = None) -> list[Path]:
    if how == ORDERS[2] and root is None:   # picked files keep the order they were picked in
        return list(paths)
    if how == ORDERS[1]:
        def mtime(p: Path) -> float:
            try:
                return p.stat().st_mtime
            except OSError:
                return 0.0
        return sorted(paths, key=lambda p: (mtime(p), natural_key(p.name)))
    base = (lambda p: natural_key(str(p.relative_to(root)))) if root else (lambda p: natural_key(p.name))
    return sorted(paths, key=base)


def separator(kind: str, name: str, eol: str, first: bool) -> str:
    if kind == SEPARATORS[1]:
        return "" if first else eol
    if kind == SEPARATORS[2]:
        return ("" if first else eol) + f"===== {name} =====" + eol
    if kind == SEPARATORS[3]:
        return "" if first else "-" * 40 + eol
    return ""


def merge(paths: list[Path], out: Path, sep: str = SEPARATORS[0], eol: str = "\r\n", bom: bool = False,
          names: dict | None = None) -> list[list]:
    """Write the merged file (never overwrites: `out` must not exist). Rows: [#, file, encoding, lines, status]."""
    if not paths:
        fail("No files to merge.")
    total = 0
    for p in paths:
        try:
            size = p.stat().st_size
        except OSError as e:
            fail(f"Cannot read {p.name} ({e.strerror or e}).")
        if size > MAX_FILE:
            fail(f"{p.name} is larger than {MAX_FILE // (1024 * 1024)} MB. Merge smaller files.")
        total += size
    if total > MAX_TOTAL:
        fail("The files add up to more than 1 GB. Merge fewer files at a time.")
    rows, first = [], True
    try:
        f = open(out, "x", encoding="utf-8", newline="")
    except FileExistsError:
        fail(f"{out.name} already exists. Choose another output name.")
    except OSError as e:
        fail(f"Cannot create {out} ({e.strerror or e}).")
    try:
        with f:
            if bom:
                f.write("﻿")
            for i, p in enumerate(paths, 1):
                label = (names or {}).get(p, p.name)
                try:
                    got = decode(p.read_bytes())
                except OSError as e:
                    rows.append([i, label, "", 0, f"not merged: {e.strerror or 'cannot read'}"])
                    continue
                if got is None:
                    rows.append([i, label, "", 0, "skipped: not a text file"])
                    continue
                text, enc = got
                text = EOL_RE.sub(eol, text)
                if text and not text.endswith(eol):
                    text += eol
                lines = text.count(eol)
                f.write(separator(sep, label, eol, first) + text)
                first = False
                rows.append([i, label, enc, lines, "merged" if lines else "merged (empty)"])
    except OSError as e:
        out.unlink(missing_ok=True)
        fail(f"Writing {out.name} failed ({e.strerror or e}); the partial file was removed.")
    if first:  # nothing was text
        out.unlink(missing_ok=True)
        fail("None of the files is a readable text file, so nothing was merged.")
    return rows
