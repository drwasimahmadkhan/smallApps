"""TODO Comment Finder core: list TODO / FIXME style notes left in source code, with file, line and author."""
from __future__ import annotations

import codecs
import os
import re
import stat as stat_mod
from pathlib import Path

from smallapps_win.spec import fail

DEFAULT_TAGS = "TODO, FIXME, HACK, XXX, BUG"
DEFAULT_TYPES = ("py, js, jsx, ts, tsx, java, kt, cs, c, cpp, h, hpp, go, rs, php, rb, swift, dart, html, css, scss, "
                 "vue, sql, sh, ps1, bat, xml, yml, yaml, md, txt")
DEFAULT_SKIP = "node_modules, .git, .svn, .hg, venv, .venv, __pycache__, build, dist, bin, obj, target, .idea, .vs, vendor"
COMMON_MARKS = r"#|//|/\*|<!--|^\s*\*"
EXTRA_MARKS = {  # comment marks only some languages use; elsewhere they are ordinary code (a--, 'text', a;b)
    ".sql": r"--", ".lua": r"--", ".hs": r"--", ".vb": r"'", ".vbs": r"'", ".bas": r"'",
    ".bat": r"(?i:\brem\b)|::", ".cmd": r"(?i:\brem\b)|::", ".ini": r";", ".asm": r";", ".reg": r";",
}
_MARKS: dict[str, re.Pattern] = {}


def comment_mark(ext: str) -> re.Pattern:
    ext = ext.lower()
    if ext not in _MARKS:
        extra = EXTRA_MARKS.get(ext)
        _MARKS[ext] = re.compile(COMMON_MARKS + ("|" + extra if extra else ""))
    return _MARKS[ext]
NEWLINE = re.compile(r"\r\n|\r|\n")
SHOW = 200


def parse_list(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"[,;\n]+", text or "") if p.strip()]


def make_tag_pattern(tags_text: str, match_case: bool) -> re.Pattern:
    tags = parse_list(tags_text)
    if not tags:
        fail("Enter at least one tag to look for, such as TODO.")
    if len(tags) > 30:
        fail("Enter at most 30 tags.")
    for t in tags:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_\-!]{0,29}", t):
            fail(f'"{t}" is not a tag. Use words like TODO, FIXME or NOTE (letters and digits, no spaces).')
    alts = "|".join(re.escape(t) for t in sorted(tags, key=len, reverse=True))
    # TAG, optional (author) or [author], optional ':' or '-', then the note
    return re.compile(r"(?<![A-Za-z0-9_])(" + alts + r")(?![A-Za-z0-9_])(?:\s*[(\[]([^)\]]{0,40})[)\]])?\s*[:\-]?\s*(.*)",
                      0 if match_case else re.IGNORECASE)


def find_in_text(text: str, pat: re.Pattern, comments_only: bool, ext: str = "") -> list[tuple[int, str, str, str]]:
    """[(line number, tag upper-cased, author, note text)]; one entry per line (the first tag on it).
    With comments_only, a comment mark of the file's language must come before the tag on the same line."""
    out = []
    mark = comment_mark(ext)
    for no, line in enumerate(NEWLINE.split(text), 1):
        m = pat.search(line)
        if not m:
            continue
        if comments_only and not mark.search(line[:m.start()]):
            continue
        note = m.group(3).strip()
        for end in ("*/", "-->"):
            if note.endswith(end):
                note = note[: -len(end)].rstrip()
        out.append((no, m.group(1).upper(), (m.group(2) or "").strip(), note[:SHOW] + (" …" if len(note) > SHOW else "")))
    return out


def decode(data: bytes) -> str | None:
    if data.startswith(codecs.BOM_UTF8):
        return data[3:].decode("utf-8", errors="replace")
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", errors="replace")
    if b"\0" in data[:8192]:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def parse_types(text: str) -> set[str]:
    out = set()
    for part in re.split(r"[\s,;]+", text or ""):
        part = part.strip().lstrip("*").lstrip(".").lower()
        if not part:
            continue
        if not re.fullmatch(r"[a-z0-9_\-]{1,15}", part):
            fail(f'"{part}" is not a file type. Use extensions like py, js, cs.')
        out.add("." + part)
    return out


def is_link(path: str) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat_mod.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # junction


def scan(folder: Path, pat: re.Pattern, types: set[str], skip_dirs: set[str], comments_only: bool = True,
         max_bytes: int = 5 << 20, max_hits: int = 20000) -> dict:
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    hits: list[tuple[str, int, str, str, str]] = []
    searched = skipped = 0
    truncated = False

    def on_error(_e):
        nonlocal skipped
        skipped += 1

    for dirpath, dirs, files in os.walk(folder, onerror=on_error):
        dirs[:] = sorted((d for d in dirs if d.lower() not in skip_dirs and not is_link(os.path.join(dirpath, d))),
                         key=str.lower)
        for name in sorted(files, key=str.lower):
            if types and os.path.splitext(name)[1].lower() not in types:
                continue
            p = os.path.join(dirpath, name)
            try:
                st = os.stat(p, follow_symlinks=False)
                if not stat_mod.S_ISREG(st.st_mode) or st.st_size > max_bytes:
                    skipped += 1
                    continue
                with open(p, "rb") as f:
                    text = decode(f.read())
            except OSError:
                skipped += 1
                continue
            if text is None:
                skipped += 1
                continue
            searched += 1
            rel = os.path.relpath(p, folder)
            for no, tag, author, note in find_in_text(text, pat, comments_only, os.path.splitext(name)[1]):
                if len(hits) >= max_hits:
                    truncated = True
                    break
                hits.append((rel, no, tag, author, note))
    return {"hits": hits, "searched": searched, "skipped": skipped, "truncated": truncated}
