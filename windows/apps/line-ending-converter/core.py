"""Line Ending Converter core: count CRLF / LF / lone CR line endings and rewrite them in bulk.

Works on the bytes, so any ASCII-compatible encoding (UTF-8, Windows-1252, Windows-1256...) is kept
exactly; UTF-16 files are decoded and re-encoded with their own BOM. Lone CR (old Mac) endings are
counted and left alone unless the user asks to convert them too."""
from __future__ import annotations

import codecs
import fnmatch
import os
import stat
import re
import shutil
from pathlib import Path

from smallapps_win.spec import fail

TARGETS = {"Windows (CRLF)": "\r\n", "Unix / Linux / macOS (LF)": "\n"}
MAX_FILE = 200 * 1024 * 1024
MAX_FILES = 50000
DEFAULT_PATTERN = "*.txt;*.csv;*.md;*.bat;*.cmd;*.ps1;*.sh;*.py;*.js;*.ts;*.html;*.css;*.json;*.xml;*.yml;*.yaml;*.ini;*.sql;*.log"



def is_link(path) -> bool:
    """A symlink or a Windows junction. These are never followed, so a scan cannot leave the chosen
    folder or loop (os.walk only skips symlinks; it walks into junctions)."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT

def patterns(text: str) -> list[str]:
    pats = [p.strip().lower() for p in re.split(r"[;,]", text or "*") if p.strip()] or ["*"]
    if any("/" in p or "\\" in p for p in pats):
        fail("The file pattern matches names only, for example *.txt (no folders).")
    return pats


def collect(folder: Path, pattern: str, recursive: bool) -> list[Path]:
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    pats = patterns(pattern)
    out = []
    for dirpath, dirs, files in os.walk(folder):
        # Version-control and package folders are never touched.
        dirs[:] = [] if not recursive else sorted(d for d in dirs if d.lower() not in (".git", ".svn", ".hg", "node_modules")
                                                  and not is_link(Path(dirpath) / d))
        for name in files:
            p = Path(dirpath) / name
            if not p.is_symlink() and any(fnmatch.fnmatchcase(name.lower(), x) for x in pats):
                out.append(p)
                if len(out) > MAX_FILES:
                    fail(f"More than {MAX_FILES:,} files match. Choose a smaller folder.")
    return sorted(out, key=lambda p: str(p).lower())


def count(text) -> tuple[int, int, int]:
    """(CRLF, LF alone, CR alone) for str or bytes."""
    crlf = text.count("\r\n" if isinstance(text, str) else b"\r\n")
    lf = text.count("\n" if isinstance(text, str) else b"\n") - crlf
    cr = text.count("\r" if isinstance(text, str) else b"\r") - crlf
    return crlf, lf, cr


def convert(text, eol: str, lone_cr: bool):
    """Every CRLF and LF (and lone CR if asked) becomes eol. Works on str or bytes."""
    if isinstance(text, bytes):
        pat = rb"\r\n|\r|\n" if lone_cr else rb"\r\n|\n"
        return re.sub(pat, eol.encode(), text)
    return re.sub(r"\r\n|\r|\n" if lone_cr else r"\r\n|\n", eol, text)


def kind(crlf: int, lf: int, cr: int) -> str:
    present = [name for name, n in (("CRLF", crlf), ("LF", lf), ("CR", cr)) if n]
    return "no line breaks" if not present else present[0] if len(present) == 1 else "mixed (" + " + ".join(present) + ")"


def read(p: Path) -> tuple[str, object]:
    """('bytes', data) for ASCII-compatible text, ('utf-16', text) for UTF-16, or ('skip', reason)."""
    try:
        if p.stat().st_size > MAX_FILE:
            return "skip", f"larger than {MAX_FILE // (1024 * 1024)} MB"
        data = p.read_bytes()
    except OSError as e:
        return "skip", f"cannot read: {e.strerror or e}"
    if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):  # same first bytes as UTF-16 LE
        return "skip", "UTF-32 text is not supported; convert it to UTF-8 first"
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        try:
            return "utf-16", data.decode("utf-16")
        except UnicodeDecodeError:
            return "skip", "damaged UTF-16 text"
    if b"\0" in data[:8192]:
        return "skip", "not a text file"
    return "bytes", data


def plan(paths: list[Path], eol: str, lone_cr: bool) -> list[dict]:
    rows = []
    for p in paths:
        how, data = read(p)
        row = {"path": p, "how": how, "found": "", "lines": 0, "status": ""}
        if how == "skip":
            row["status"] = "skip: " + data
        else:
            crlf, lf, cr = count(data)
            row.update(found=kind(crlf, lf, cr), lines=crlf + lf + cr)
            new = convert(data, eol, lone_cr)
            row["status"] = "already OK" if new == data else "convert"
            if cr and not lone_cr:
                row["status"] += f" ({cr} lone CR left as is)"
        rows.append(row)
    return rows


def apply(rows: list[dict], eol: str, lone_cr: bool) -> tuple[int, int]:
    """Rewrite each 'convert' file safely (new file first, then swap). Returns (converted, failed)."""
    done = failed = 0
    for row in rows:
        if not row["status"].startswith("convert"):
            continue
        p: Path = row["path"]
        how, data = read(p)  # read again: the file may have changed since the preview
        if how == "skip":
            row["status"] = "failed: " + data
            failed += 1
            continue
        new = convert(data, eol, lone_cr)
        if how == "utf-16":
            bom = codecs.BOM_UTF16_LE if p.read_bytes()[:2] == codecs.BOM_UTF16_LE else codecs.BOM_UTF16_BE
            new = bom + new.encode("utf-16-le" if bom == codecs.BOM_UTF16_LE else "utf-16-be")
        tmp = p.with_name(p.name + ".eol-tmp")
        try:
            with open(tmp, "xb") as f:
                f.write(new)
        except OSError as e:
            row["status"] = f"failed: {e.strerror or e}"
            failed += 1
            continue
        try:
            shutil.copymode(p, tmp)   # keep permissions such as the executable bit of a .sh file
            os.replace(tmp, p)
            row["status"] = "converted"
            done += 1
        except OSError as e:
            tmp.unlink(missing_ok=True)
            row["status"] = f"failed: {e.strerror or e} (read-only or in use?)"
            failed += 1
    return done, failed
