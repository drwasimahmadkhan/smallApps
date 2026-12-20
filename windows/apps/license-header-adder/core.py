"""License Header Adder core: put a copyright / license comment at the top of source files.

Each file type gets its own comment style (# for Python, // for JavaScript, /* */ for C and CSS, <!-- -->
for HTML). The first lines that must stay first are kept first: a byte-order mark, a #! line, a Python
coding line, <?xml ...?>, <!DOCTYPE ...> and <?php. Line endings (CRLF or LF) are kept. Files that already
mention a copyright or license near the top are left alone, so running twice adds nothing twice. The same
header can be taken off again with "Remove", which only removes an exact match.
"""
from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from smallapps_win.files import WalkStats, walk_files
from smallapps_win.spec import fail

MAX_BYTES = 5 * 1024 * 1024
MAX_FILES = 20000
LOOK_LINES = 30
DEFAULT_TYPES = "py, js, ts, jsx, tsx, java, kt, c, h, cpp, hpp, cs, go, rs, php, swift, css, scss, html, sh, sql"
DEFAULT_SKIP = ".git, node_modules, venv, .venv, env, build, dist, __pycache__, vendor, target, bin, obj, .idea, .vs"

LINE = {  # extension -> line comment
    "py": "#", "pyw": "#", "rb": "#", "sh": "#", "bash": "#", "ps1": "#", "r": "#", "pl": "#", "yaml": "#",
    "yml": "#", "toml": "#", "cmake": "#", "tf": "#", "dockerfile": "#",
    "js": "//", "mjs": "//", "cjs": "//", "ts": "//", "jsx": "//", "tsx": "//", "java": "//", "kt": "//", "kts": "//",
    "cpp": "//", "cc": "//", "cxx": "//", "hpp": "//", "hh": "//", "cs": "//", "go": "//", "rs": "//", "swift": "//",
    "scala": "//", "dart": "//", "php": "//", "scss": "//", "less": "//", "groovy": "//", "gradle": "//",
    "sql": "--", "lua": "--", "hs": "--", "ada": "--", "vb": "'", "bas": "'", "bat": "REM", "cmd": "REM",
    "m": "%", "tex": "%", "erl": "%", "ini": ";", "asm": ";", "lisp": ";;", "clj": ";;", "el": ";;",
}
BLOCK = {"c": ("/*", " *", " */"), "h": ("/*", " *", " */"), "css": ("/*", " *", " */"),
         "html": ("<!--", "  ", "-->"), "htm": ("<!--", "  ", "-->"), "xml": ("<!--", "  ", "-->"),
         "svg": ("<!--", "  ", "-->"), "vue": ("<!--", "  ", "-->"), "xaml": ("<!--", "  ", "-->"),
         "csproj": ("<!--", "  ", "-->"), "md": ("<!--", "  ", "-->")}

SPDX = {"MIT": "MIT", "Apache-2.0": "Apache-2.0", "GPL-3.0-or-later": "GPL-3.0-or-later",
        "BSD-3-Clause": "BSD-3-Clause", "MPL-2.0": "MPL-2.0", "LGPL-3.0-or-later": "LGPL-3.0-or-later"}
PROPRIETARY, CUSTOM = "All rights reserved (private code)", "My own text below"
LICENSES = [*SPDX, PROPRIETARY, CUSTOM]
PREVIEW, ADD, REMOVE = "Preview", "Add headers", "Remove headers added with this text"
ACTIONS = [PREVIEW, ADD, REMOVE]
NOTICE = re.compile(r"copyright|\(c\)\s*\d{4}|©|spdx-license-identifier|licensed under|license:|all rights reserved",
                    re.IGNORECASE)


def parse_types(value) -> list[str]:
    exts = []
    for part in re.split(r"[,;\s]+", str(value or "")):
        e = part.strip().lstrip("*").lstrip(".").lower()
        if not e:
            continue
        if not re.fullmatch(r"[a-z0-9+_-]{1,12}", e):
            fail(f'"{part}" is not a file type. Write types like py, js, cs.')
        if e not in LINE and e not in BLOCK:
            fail(f'.{e} files: no known comment style. Known: {", ".join(sorted(set(LINE) | set(BLOCK)))}.')
        exts.append(e)
    if not exts:
        fail("Type at least one file type, e.g. py, js.")
    return sorted(set(exts))


def parse_year(value) -> str:
    t = re.sub(r"\s+", "", str(value or ""))
    m = re.fullmatch(r"(\d{4})(?:[-–](\d{4}))?", t)
    if not m:
        fail(f'Year "{value}" should be like 2026 or 2020-2026.')
    a, b = int(m[1]), int(m[2] or m[1])
    if not (1970 <= a <= 2100 and 1970 <= b <= 2100):
        fail("The year must be between 1970 and 2100.")
    if b < a:
        fail(f"The year range {t} goes backwards.")
    return f"{a}-{b}" if b != a else str(a)


def header_lines(license_id: str, holder, year, custom) -> list[str]:
    who = " ".join(str(holder or "").split())
    if len(who) > 120:
        fail("Copyright holder is too long (at most 120 characters).")
    if license_id == CUSTOM:
        text = str(custom or "").replace("\r\n", "\n").strip("\n")
        if not text.strip():
            fail("Type the header text (you can use {year} and {holder}).")
        if "{holder}" in text and not who:
            fail("Type the copyright holder (the text uses {holder}).")
        out = [ln.rstrip() for ln in text.replace("{year}", year).replace("{holder}", who).split("\n")]
        if len(out) > 40:
            fail("The header is longer than 40 lines; a short notice that points to LICENSE is better.")
        if any("*/" in ln or "-->" in ln for ln in out):
            fail("The header text cannot contain */ or --> (they would end the comment early).")
        return out
    if not who:
        fail("Type the copyright holder: your name or your company's.")
    if license_id == PROPRIETARY:
        return [f"Copyright (c) {year} {who}. All rights reserved."]
    if license_id not in SPDX:
        fail("Choose a license.")
    return [f"Copyright (c) {year} {who}", f"SPDX-License-Identifier: {SPDX[license_id]}"]


def comment(ext: str, lines: list[str]) -> list[str]:
    if ext in BLOCK:
        start, mid, end = BLOCK[ext]
        return [start] + [(mid + " " + ln).rstrip() if mid.strip() else (mid + ln).rstrip() for ln in lines] + [end]
    c = LINE[ext]
    return [(c + " " + ln).rstrip() for ln in lines]


@dataclass
class Plan:
    path: Path
    rel: str
    status: str          # "add", "remove", or why it is skipped
    style: str = ""
    new: bytes | None = None


def _split_keep(text: str, ext: str) -> tuple[list[str], list[str]]:
    """(lines that must stay on top, the rest)."""
    lines = text.split("\n")
    keep = 0
    if lines and lines[0].startswith("#!"):
        keep = 1
    if ext in ("py", "pyw") and len(lines) > keep and re.match(r"^[ \t\f]*#.*?coding[:=]", lines[keep]):
        keep += 1
    first = lines[keep].lstrip().lower() if len(lines) > keep else ""
    if first.startswith("<?xml") or first.startswith("<!doctype"):
        keep += 1
        nxt = lines[keep].lstrip().lower() if len(lines) > keep else ""
        if first.startswith("<?xml") and nxt.startswith("<!doctype"):
            keep += 1
    if ext == "php" and first.startswith("<?php"):
        keep += 1
    return lines[:keep], lines[keep:]


def plan_file(path: Path, rel: str, header: list[str], mode: str) -> Plan:
    ext = path.suffix.lower().lstrip(".") or path.name.lower()
    try:
        if path.stat().st_size > MAX_BYTES:
            return Plan(path, rel, "skipped: larger than 5 MB")
        raw = path.read_bytes()
    except OSError as e:
        return Plan(path, rel, f"failed: cannot read ({e.strerror or e})")
    if b"\0" in raw[:8192]:
        return Plan(path, rel, "skipped: binary file")
    if path.name.lower().endswith((".min.js", ".min.css")):
        return Plan(path, rel, "skipped: minified file")
    bom = raw.startswith(b"\xef\xbb\xbf")
    try:
        text = raw[3 if bom else 0:].decode("utf-8")
    except UnicodeDecodeError:
        return Plan(path, rel, "skipped: not UTF-8 text")
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")
    top, rest = _split_keep(text, ext)
    block = comment(ext, header)
    style = BLOCK[ext][0] + " " + BLOCK[ext][2] if ext in BLOCK else LINE[ext]
    if mode == REMOVE:
        if rest[:len(block)] != block:
            return Plan(path, rel, "skipped: no matching header", style)
        after = rest[len(block):]
        if after and after[0] == "":
            after = after[1:]
        new = "\n".join(top + after)
        status = "remove"
    else:
        if rest[:len(block)] == block:
            return Plan(path, rel, "skipped: this header is already there", style)
        if any(NOTICE.search(ln) for ln in rest[:LOOK_LINES]):
            return Plan(path, rel, "skipped: already has a copyright or license notice", style)
        body = rest if any(s.strip() for s in rest) else []
        new = "\n".join(top + block + ([""] + body if body else [""]))
        status = "add"
    data = new.replace("\n", nl).encode("utf-8")
    return Plan(path, rel, status, style, (b"\xef\xbb\xbf" if bom else b"") + data)


def plan_folder(folder: Path, types: list[str], skip_names: list[str], header: list[str], mode: str,
                stats: WalkStats) -> list[Plan]:
    plans = []
    for p in walk_files(folder, skip_names=skip_names, stats=stats):
        ext = p.suffix.lower().lstrip(".")
        if ext not in types:
            continue
        if len(plans) >= MAX_FILES:
            fail(f"More than {MAX_FILES:,} matching files: choose a smaller folder or fewer file types.")
        plans.append(plan_file(p, p.relative_to(folder).as_posix(), header, mode))
    plans.sort(key=lambda x: x.rel.lower())
    return plans


def write(plan: Plan) -> str:
    """Write the changed file (through a temporary file, keeping its permissions). '' or the reason it failed."""
    tmp = plan.path.with_name(plan.path.name + ".header-tmp")
    try:
        with open(tmp, "xb") as f:
            f.write(plan.new)
        try:
            shutil.copymode(plan.path, tmp)
        except OSError:
            pass
        os.replace(tmp, plan.path)
        return ""
    except FileExistsError:
        return f"failed: {tmp.name} is in the way"
    except PermissionError:
        _drop(tmp)
        return "failed: file is read-only or open in another program"
    except OSError as e:
        _drop(tmp)
        return f"failed: {e.strerror or e}"


def _drop(tmp: Path) -> None:
    try:
        tmp.unlink(missing_ok=True)
    except OSError:
        pass


def parse_skip(value) -> list[str]:
    return [p.strip() for p in re.split(r"[,;]+", str(value or "")) if p.strip()]
