"""Encoding Converter core: find out how a text file is encoded and rewrite it as UTF-8.

Detection is by BOM, then "is it valid UTF-8?". Files that are not UTF-8 are read with the legacy
code page the user picks (there is no reliable way to tell Windows-1252 from Windows-1256 by the bytes
alone), and a file that does not decode cleanly in that code page is reported, never half-converted."""
from __future__ import annotations

import codecs
import fnmatch
import os
import stat
import re
from pathlib import Path

from smallapps_win.spec import fail

LEGACY = {
    "Windows-1252 (English / Western Europe)": "cp1252",
    "Windows-1256 (Urdu / Arabic)": "cp1256",
    "Windows-1251 (Cyrillic)": "cp1251",
    "Windows-1250 (Central Europe)": "cp1250",
    "ISO-8859-1 (Latin-1)": "latin-1",
    "GBK (Chinese)": "gbk",
}
ACTIONS = ["Preview", "Save converted copies in another folder", "Convert in place (keep a .bak copy)"]
MAX_FILE = 100 * 1024 * 1024
MAX_FILES = 20000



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


def collect(folder: Path, pattern: str, recursive: bool, skip: Path | None = None) -> list[Path]:
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    pats = patterns(pattern)
    skip_key = os.path.normcase(str(skip.resolve())) if skip else None
    out = []
    for dirpath, dirs, files in os.walk(folder):
        if not recursive:
            dirs[:] = []
        else:
            dirs[:] = [d for d in dirs if not is_link(Path(dirpath) / d)
                       and not (skip_key and os.path.normcase(str((Path(dirpath) / d).resolve())) == skip_key)]
        for name in files:
            p = Path(dirpath) / name
            if p.is_symlink() or name.lower().endswith(".bak"):
                continue
            if any(fnmatch.fnmatchcase(name.lower(), x) for x in pats):
                out.append(p)
                if len(out) > MAX_FILES:
                    fail(f"More than {MAX_FILES:,} files match. Choose a smaller folder.")
    return sorted(out, key=lambda p: str(p).lower())


def looks_utf16(data: bytes) -> str | None:
    """UTF-16 without a BOM: ASCII-heavy text has a zero in every other byte."""
    if len(data) < 4 or len(data) % 2:
        return None
    sample = data[:4096]
    even, odd = sample[0::2].count(0), sample[1::2].count(0)
    half = len(sample) // 2
    if odd > 0.4 * half and even < 0.05 * half:
        return "utf-16-le"
    if even > 0.4 * half and odd < 0.05 * half:
        return "utf-16-be"
    return None


def detect(data: bytes, legacy: str) -> tuple[str, str]:
    """(codec, label). codec is '' when the file is not text or cannot be decoded."""
    if data.startswith(codecs.BOM_UTF8):
        return "utf-8-sig", "UTF-8 with BOM"
    if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):  # before UTF-16: same first two bytes
        return "utf-32", "UTF-32"
    if data.startswith(codecs.BOM_UTF16_LE):
        return "utf-16", "UTF-16 LE"
    if data.startswith(codecs.BOM_UTF16_BE):
        return "utf-16", "UTF-16 BE"
    u16 = looks_utf16(data)
    if u16:
        return u16, "UTF-16 (no BOM)"
    if b"\0" in data[:8192]:
        return "", "not a text file"
    try:
        data.decode("utf-8")
        return "utf-8", "ASCII" if data.isascii() else "UTF-8"
    except UnicodeDecodeError:
        pass
    name = next(k for k, v in LEGACY.items() if v == legacy).split(" (")[0]
    try:
        data.decode(legacy)
        return legacy, name
    except UnicodeDecodeError:
        return "", f"not valid {name}"


def plan(paths: list[Path], legacy: str, bom: bool) -> list[dict]:
    rows = []
    for p in paths:
        row = {"path": p, "codec": "", "label": "", "action": "", "sample": ""}
        try:
            if p.stat().st_size > MAX_FILE:
                row.update(label="too big", action=f"skip: larger than {MAX_FILE // (1024 * 1024)} MB")
                rows.append(row)
                continue
            data = p.read_bytes()
        except OSError as e:
            row.update(label="cannot read", action=f"skip: {e.strerror or e}")
            rows.append(row)
            continue
        codec, label = detect(data, legacy)
        row.update(codec=codec, label=label)
        if not codec:
            row["action"] = "skip: " + ("not a text file" if label == "not a text file"
                                        else "some bytes do not fit that code page; try another one")
        else:
            text = data.decode(codec)
            if codec == "utf-16" or codec == "utf-8-sig":
                text = text.lstrip("﻿") if codec == "utf-8-sig" else text
            row["text"] = text
            row["sample"] = next((l.strip() for l in text.splitlines() if l.strip()), "")[:60]
            already = (codec == "utf-8" and not bom) or (codec == "utf-8-sig" and bom)
            row["action"] = "already UTF-8" + (" with BOM" if bom else "") if already else "convert"
        rows.append(row)
    return rows


def encode(text: str, bom: bool) -> bytes:
    return (codecs.BOM_UTF8 if bom else b"") + text.encode("utf-8")


def _write_new(path: Path, data: bytes) -> None:
    with open(path, "xb") as f:
        f.write(data)


def apply(rows: list[dict], bom: bool, root: Path, out_dir: Path | None) -> tuple[int, int]:
    """Convert the 'convert' rows. With out_dir: write copies there (same sub-folders, never overwrite).
    Without: replace each file after saving the original as name.ext.bak. Returns (converted, failed)."""
    done = failed = 0
    for row in rows:
        if row["action"] != "convert":
            continue
        p: Path = row["path"]
        data = encode(row["text"], bom)
        try:
            if out_dir is not None:
                target = out_dir / p.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    raise FileExistsError(f"{target.name} already exists there")
                _write_new(target, data)
            else:
                bak = p.with_name(p.name + ".bak")
                if bak.exists():
                    raise FileExistsError(f"{bak.name} already exists")
                tmp = p.with_name(p.name + ".converting")
                _write_new(tmp, data)
                os.replace(p, bak)       # original kept byte for byte
                try:
                    os.replace(tmp, p)
                except OSError:
                    os.replace(bak, p)   # put the original back
                    raise
            row["action"] = "converted"
            done += 1
        except OSError as e:
            row["action"] = f"failed: {e.strerror or e}"
            failed += 1
            if out_dir is None:
                p.with_name(p.name + ".converting").unlink(missing_ok=True)
    return done, failed
