"""Code Line Counter core: blank, comment and code lines per language, cloc-style.

A line with any code on it counts as code (even with a comment after it); a line with only a comment counts as
comment; an empty or whitespace-only line is blank. Python docstrings count as comments, like cloc."""
from __future__ import annotations

import codecs
import os
import re
import stat as stat_mod
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.spec import fail

C_BLOCK = [("/*", "*/")]


@dataclass
class Lang:
    name: str
    line: tuple[str, ...] = ()
    block: list = field(default_factory=list)
    quotes: str = "\"'"
    docstrings: bool = False       # Python: a triple-quoted string that starts a line is a comment
    lower: bool = False            # Batch: REM in any case


C_LIKE = dict(line=("//",), block=C_BLOCK)
LANGS = {
    "Python": Lang("Python", ("#",), docstrings=True),
    "C": Lang("C", **C_LIKE), "C++": Lang("C++", **C_LIKE), "C/C++ header": Lang("C/C++ header", **C_LIKE),
    "C#": Lang("C#", **C_LIKE), "Java": Lang("Java", **C_LIKE), "JavaScript": Lang("JavaScript", **C_LIKE, quotes="\"'`"),
    "TypeScript": Lang("TypeScript", **C_LIKE, quotes="\"'`"), "Kotlin": Lang("Kotlin", **C_LIKE),
    "Swift": Lang("Swift", **C_LIKE), "Go": Lang("Go", **C_LIKE, quotes="\"`"), "Rust": Lang("Rust", **C_LIKE, quotes="\""),
    "Dart": Lang("Dart", **C_LIKE), "Scala": Lang("Scala", **C_LIKE), "Groovy/Gradle": Lang("Groovy/Gradle", **C_LIKE),
    "PHP": Lang("PHP", ("//", "#"), C_BLOCK), "CSS": Lang("CSS", (), C_BLOCK),
    "SCSS/Less": Lang("SCSS/Less", **C_LIKE),
    "HTML": Lang("HTML", (), [("<!--", "-->")], quotes=""), "XML": Lang("XML", (), [("<!--", "-->")], quotes=""),
    "Vue/Svelte": Lang("Vue/Svelte", ("//",), [("<!--", "-->"), ("/*", "*/")], quotes=""),
    "SQL": Lang("SQL", ("--",), C_BLOCK, quotes="'"),
    "Shell": Lang("Shell", ("#",)), "PowerShell": Lang("PowerShell", ("#",), [("<#", "#>")]),
    "Batch": Lang("Batch", ("rem ", "::", "@rem "), quotes="", lower=True),
    "Ruby": Lang("Ruby", ("#",)), "Perl": Lang("Perl", ("#",)), "R": Lang("R", ("#",)),
    "Lua": Lang("Lua", ("--",), [("--[[", "]]")]), "Visual Basic": Lang("Visual Basic", ("'",), quotes="\""),
    "YAML": Lang("YAML", ("#",)), "TOML": Lang("TOML", ("#",)), "JSON": Lang("JSON", ()),
    "Markdown": Lang("Markdown", (), [("<!--", "-->")], quotes=""),
}
# order matters in a Lang's line/block lists: '--[[' is checked before '--' because blocks are tried first
EXTENSIONS = {
    ".py": "Python", ".pyw": "Python", ".c": "C", ".cpp": "C++", ".cc": "C++", ".cxx": "C++", ".h": "C/C++ header",
    ".hpp": "C/C++ header", ".hh": "C/C++ header", ".cs": "C#", ".java": "Java", ".js": "JavaScript",
    ".mjs": "JavaScript", ".cjs": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".kt": "Kotlin", ".kts": "Kotlin", ".swift": "Swift", ".go": "Go", ".rs": "Rust", ".dart": "Dart",
    ".scala": "Scala", ".groovy": "Groovy/Gradle", ".gradle": "Groovy/Gradle", ".php": "PHP", ".css": "CSS",
    ".scss": "SCSS/Less", ".less": "SCSS/Less", ".html": "HTML", ".htm": "HTML", ".xml": "XML", ".xaml": "XML",
    ".vue": "Vue/Svelte", ".svelte": "Vue/Svelte", ".sql": "SQL", ".sh": "Shell", ".bash": "Shell",
    ".ps1": "PowerShell", ".psm1": "PowerShell", ".bat": "Batch", ".cmd": "Batch", ".rb": "Ruby", ".pl": "Perl",
    ".r": "R", ".lua": "Lua", ".vb": "Visual Basic", ".yml": "YAML", ".yaml": "YAML", ".toml": "TOML",
    ".json": "JSON", ".md": "Markdown",
}
DEFAULT_SKIP = ("node_modules, .git, .svn, .hg, venv, .venv, env, __pycache__, build, dist, bin, obj, target, "
                ".idea, .vs, .gradle, vendor, packages, .next, coverage")
NEWLINE = re.compile(r"\r\n|\r|\n")
MINIFIED = re.compile(r"[.-]min\.(js|css)$", re.I)


def classify(text: str, lang: Lang, state):
    """('blank' | 'comment' | 'code', state carried to the next line). state is None or (end marker, is_comment)."""
    probe = text.lower() if lang.lower else text
    pos, n = 0, len(text)
    has_code = has_comment = False
    while pos < n:
        if state:
            end, is_comment = state
            j = probe.find(end, pos)
            if is_comment:
                has_comment = True
            else:
                has_code = True
            if j < 0:
                break
            pos, state = j + len(end), None
            continue
        ch = text[pos]
        if ch.isspace():
            pos += 1
            continue
        if lang.docstrings and probe.startswith(('"""', "'''"), pos):
            q = probe[pos:pos + 3]
            state = (q, not has_code)  # at the start of a line it is a docstring (comment); after code, a string
            pos += 3
            continue
        opened = next(((a, b) for a, b in lang.block if probe.startswith(a, pos)), None)
        if opened:
            state = (opened[1], True)
            has_comment = True
            pos += len(opened[0])
            continue
        if any(probe.startswith(m, pos) for m in lang.line) or (lang.lower and probe[pos:] == "rem"):
            has_comment = True
            break
        has_code = True
        if ch in lang.quotes:
            pos += 1
            while pos < n and text[pos] != ch:
                pos += 2 if text[pos] == "\\" else 1
        pos += 1
    return ("code" if has_code else "comment" if has_comment else "blank"), state


def count_text(text: str, lang: Lang) -> dict[str, int]:
    out = {"blank": 0, "comment": 0, "code": 0}
    if not text:
        return out
    lines = NEWLINE.split(text)
    if lines and lines[-1] == "":
        lines.pop()  # the line break at the end of the last line does not start another line
    state = None
    for line in lines:
        kind, state = classify(line, lang, state)
        out[kind] += 1
    return out


def decode(data: bytes) -> str | None:
    if data.startswith(codecs.BOM_UTF8):
        return data[3:].decode("utf-8", errors="replace")
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", errors="replace")
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def parse_names(text: str) -> set[str]:
    return {p.strip().lower() for p in re.split(r"[,;\n]+", text or "") if p.strip()}


def parse_exts(text: str) -> set[str]:
    out = set()
    for part in re.split(r"[\s,;]+", text or ""):
        part = part.strip().lstrip("*").lstrip(".").lower()
        if not part:
            continue
        if "." + part not in EXTENSIONS:
            fail(f'"{part}" is not a file type this counter knows. Known: ' + ", ".join(sorted(e[1:] for e in EXTENSIONS)))
        out.add("." + part)
    return out


def is_link(path: str) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat_mod.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # junction


def count_folder(folder: Path, skip_dirs: set[str], only: set[str] | None = None, max_bytes: int = 5 << 20,
                 skip_minified: bool = True) -> dict:
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    langs: dict[str, dict[str, int]] = {}
    skipped = {"big": 0, "minified": 0, "binary": 0, "unreadable": 0, "links": 0}
    files = 0

    def on_error(_e):
        skipped["unreadable"] += 1

    for dirpath, dirs, names in os.walk(folder, onerror=on_error):
        keep = []
        for d in dirs:
            if d.lower() in skip_dirs:
                continue
            if is_link(os.path.join(dirpath, d)):
                skipped["links"] += 1
                continue
            keep.append(d)
        dirs[:] = keep
        for name in names:
            ext = os.path.splitext(name)[1].lower()
            lang_name = EXTENSIONS.get(ext)
            if not lang_name or (only and ext not in only):
                continue
            p = os.path.join(dirpath, name)
            if skip_minified and MINIFIED.search(name):
                skipped["minified"] += 1
                continue
            try:
                st = os.stat(p, follow_symlinks=False)
                if not stat_mod.S_ISREG(st.st_mode):
                    continue
                if st.st_size > max_bytes:
                    skipped["big"] += 1
                    continue
                with open(p, "rb") as f:
                    text = decode(f.read())
            except OSError:
                skipped["unreadable"] += 1
                continue
            if text is None:
                skipped["binary"] += 1
                continue
            c = count_text(text, LANGS[lang_name])
            row = langs.setdefault(lang_name, {"files": 0, "blank": 0, "comment": 0, "code": 0})
            row["files"] += 1
            for k, val in c.items():
                row[k] += val
            files += 1
    return {"langs": langs, "files": files, "skipped": skipped}
