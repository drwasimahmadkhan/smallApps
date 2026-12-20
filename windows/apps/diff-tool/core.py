"""Diff Tool core: compare two text files (or Word .docx files) line by line, side by side, with the words that
changed inside a line, and write the result as a unified diff or a side-by-side web page."""
from __future__ import annotations

import bisect
import difflib
import html
import re
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.spec import fail

MAX_BYTES = 20 * 1024 * 1024
MAX_LINES = 50_000
MAX_ROWS = 20_000
EOL_RE = re.compile(r"\r\n|\r|\n")


@dataclass
class Doc:
    path: Path
    lines: list[str]
    encoding: str
    eol: str            # "Windows (CRLF)", "Unix (LF)", "old Mac (CR)", "mixed" or "none"
    raw: bytes = b""


@dataclass
class Report:
    rows: list[list] = field(default_factory=list)   # [line A, text A, mark, line B, text B, what changed]
    same: int = 0
    changed: int = 0
    removed: int = 0
    added: int = 0
    hidden_rows: int = 0
    ignored: int = 0      # lines counted as the same only because case or spaces were ignored
    rough: bool = False   # a long repetitive stretch was shown as changed without matching it line by line


# ---------- reading ----------

def decode(data: bytes) -> tuple[str, str] | None:
    """(text, encoding name), or None for a binary file."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", "replace"), "UTF-8 with BOM"
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace"), "UTF-16"
    if b"\0" in data[:8192]:
        return None
    try:
        return data.decode("utf-8"), "UTF-8"
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace"), "Windows-1252 (ANSI)"


def line_endings(text: str) -> str:
    kinds = {m for m in EOL_RE.findall(text)}
    if not kinds:
        return "none"
    if len(kinds) > 1:
        return "mixed"
    return {"\r\n": "Windows (CRLF)", "\n": "Unix (LF)", "\r": "old Mac (CR)"}[kinds.pop()]


def docx_lines(path: Path) -> list[str]:
    """The paragraphs of a Word file, one per line (tables give one line per cell's paragraph)."""
    try:
        with zipfile.ZipFile(path) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > 10 * MAX_BYTES:
                fail(f"{path.name} is too big to compare.")
            xml = z.read(info).decode("utf-8", "replace")
    except (zipfile.BadZipFile, KeyError, EOFError, zlib.error, NotImplementedError, RuntimeError):
        fail(f"{path.name} is not a readable Word .docx file (damaged or password protected?).")
    xml = re.sub(r"<w:tab/>", "\t", xml)
    xml = re.sub(r"<w:br/>|<w:cr/>", " ", xml)
    paras = re.findall(r"<w:p[ >].*?</w:p>|<w:p/>", xml, re.S)
    return [html.unescape(re.sub(r"<[^>]+>", "", p)) for p in paras]


def read(path: Path) -> Doc:
    try:
        size = path.stat().st_size
        if size > MAX_BYTES:
            fail(f"{path.name} is larger than {MAX_BYTES // (1024 * 1024)} MB; this tool compares text files up to that size.")
        if path.suffix.lower() == ".docx":
            lines = docx_lines(path)
            if len(lines) > MAX_LINES:
                fail(f"{path.name} has more than {MAX_LINES:,} paragraphs; this tool compares files up to that length.")
            return Doc(path, lines, "Word document", "none")
        data = path.read_bytes()
    except OSError as e:
        fail(f"Could not read {path.name} ({e.strerror or e}).")
    got = decode(data)
    if got is None:
        return Doc(path, [], "binary", "none", data)
    text, enc = got
    lines = EOL_RE.split(text) if text else []
    if lines and lines[-1] == "":  # the line break at the end of the last line starts no new line
        lines.pop()
    if len(lines) > MAX_LINES:
        fail(f"{path.name} has more than {MAX_LINES:,} lines; this tool compares files up to that length.")
    return Doc(path, lines, enc, line_endings(text), data)


# ---------- comparing ----------

def key(line: str, ignore_case: bool, ignore_space: bool) -> str:
    if ignore_space:  # like diff -w: spaces and tabs anywhere are ignored ("Ali,  Lahore" = "Ali,Lahore")
        line = "".join(line.split())
    return line.casefold() if ignore_case else line


def word_changes(a: str, b: str, limit: int = 3) -> str:
    """What changed inside a line, word by word: '"100" -> "120"; added "only"'."""
    wa, wb = re.findall(r"\s+|\w+|[^\w\s]", a), re.findall(r"\s+|\w+|[^\w\s]", b)
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes():
        old, new = "".join(wa[i1:i2]).strip(), "".join(wb[j1:j2]).strip()
        if tag == "equal" or (not old and not new):
            continue
        if tag == "replace" and old and new:
            out.append(f'"{old[:40]}" -> "{new[:40]}"')
        elif old:
            out.append(f'removed "{old[:40]}"')
        elif new:
            out.append(f'added "{new[:40]}"')
    if not out:
        return "spaces only"
    more = len(out) - limit
    return "; ".join(out[:limit]) + (f"; and {more} more" if more > 0 else "")


SMALL_BLOCK = 2_000_000  # a stretch without unique lines is matched line by line only up to lines A x lines B


def _lis(pairs: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Longest run of pairs whose second numbers rise (pairs are sorted by the first): patience sorting."""
    tails: list[int] = []          # second number ending the best run of each length
    tail_at: list[int] = []        # index into pairs of that end
    back = [-1] * len(pairs)
    for k, (_, j) in enumerate(pairs):
        pos = bisect.bisect_left(tails, j)
        if pos == len(tails):
            tails.append(j)
            tail_at.append(k)
        else:
            tails[pos], tail_at[pos] = j, k
        back[k] = tail_at[pos - 1] if pos else -1
    out, k = [], tail_at[-1] if tail_at else -1
    while k >= 0:
        out.append(pairs[k])
        k = back[k]
    return out[::-1]


def matching_pairs(a: list[str], b: list[str]) -> tuple[list[tuple[int, int]], bool]:
    """(line pairs (i, j) that stay the same, in order; True if some long stretch was too repetitive to match).

    Patience diff: lines that occur exactly once in both files anchor the match, the stretches between them are
    matched again the same way, and small stretches with no such line are left to difflib. This stays fast on
    big files, where difflib alone slows to minutes."""
    pairs: list[tuple[int, int]] = []
    rough = False
    stack: list = [("range", 0, len(a), 0, len(b))]   # done last-in first-out, so pushed in reverse order
    while stack:
        task = stack.pop()
        if task[0] == "pairs":
            pairs += task[1]
            continue
        _, alo, ahi, blo, bhi = task
        while alo < ahi and blo < bhi and a[alo] == b[blo]:  # same first lines
            pairs.append((alo, blo))
            alo, blo = alo + 1, blo + 1
        tail = []
        while alo < ahi and blo < bhi and a[ahi - 1] == b[bhi - 1]:  # same last lines
            ahi, bhi = ahi - 1, bhi - 1
            tail.append((ahi, bhi))
        tail.reverse()
        if alo < ahi and blo < bhi:
            once_a: dict[str, int] = {}
            for i in range(alo, ahi):
                once_a[a[i]] = -1 if a[i] in once_a else i
            once_b: dict[str, int] = {}
            for j in range(blo, bhi):
                once_b[b[j]] = -1 if b[j] in once_b else j
            anchors = _lis(sorted((i, once_b[x]) for x, i in once_a.items() if i >= 0 and once_b.get(x, -1) >= 0))
            if not anchors and (ahi - alo) * (bhi - blo) > SMALL_BLOCK:
                anchors = _lis(_rare_pairs(a, b, alo, ahi, blo, bhi))
            if anchors:
                todo, pi, pj = [], alo, blo
                for i, j in anchors:
                    todo += [("range", pi, i, pj, j), ("pairs", [(i, j)])]
                    pi, pj = i + 1, j + 1
                todo += [("range", pi, ahi, pj, bhi), ("pairs", tail)]
                stack.extend(reversed(todo))
                continue
            if (ahi - alo) * (bhi - blo) <= SMALL_BLOCK:
                sm = difflib.SequenceMatcher(None, a[alo:ahi], b[blo:bhi], autojunk=False)
                for x, y, n in sm.get_matching_blocks():
                    pairs += [(alo + x + k, blo + y + k) for k in range(n)]
            else:
                rough = True  # long and repetitive with nothing unique to hold on to: shown as changed
        pairs += tail
    return pairs, rough


def _rare_pairs(a, b, alo, ahi, blo, bhi, most: int = 64) -> list[tuple[int, int]]:
    """For a long stretch with no line that is unique on both sides: pair the 1st, 2nd, 3rd... time a line
    appears in A with the same time it appears in B, for lines that appear at most `most` times on each side."""
    at_a: dict[str, list[int]] = {}
    for i in range(alo, ahi):
        at_a.setdefault(a[i], []).append(i)
    at_b: dict[str, list[int]] = {}
    for j in range(blo, bhi):
        at_b.setdefault(b[j], []).append(j)
    out = []
    for x, ia in at_a.items():
        jb = at_b.get(x)
        if jb and len(ia) <= most and len(jb) <= most:
            out += zip(ia, jb)
    return sorted(out)


def opcodes(pairs: list[tuple[int, int]], na: int, nb: int) -> list[tuple[str, int, int, int, int]]:
    """difflib-style opcodes from the matching line pairs."""
    ops, i, j, k = [], 0, 0, 0
    while k <= len(pairs):
        ni, nj = pairs[k] if k < len(pairs) else (na, nb)
        if i < ni or j < nj:
            ops.append(("replace" if i < ni and j < nj else "delete" if i < ni else "insert", i, ni, j, nj))
        if k == len(pairs):
            break
        run = 0
        while k + run < len(pairs) and pairs[k + run] == (ni + run, nj + run):
            run += 1
        ops.append(("equal", ni, ni + run, nj, nj + run))
        i, j, k = ni + run, nj + run, k + run
    return ops


def compare(a: list[str], b: list[str], context: int = 3, ignore_case: bool = False,
            ignore_space: bool = False) -> Report:
    """Side-by-side rows of the differences with `context` unchanged lines around each (-1 = every line)."""
    ka = [key(x, ignore_case, ignore_space) for x in a]
    kb = [key(x, ignore_case, ignore_space) for x in b]
    pairs, rough = matching_pairs(ka, kb)
    rep = Report(rough=rough)
    ops = opcodes(pairs, len(a), len(b))

    def add(row):
        if len(rep.rows) < MAX_ROWS:
            rep.rows.append(row)
        else:
            rep.hidden_rows += 1

    for n, (tag, i1, i2, j1, j2) in enumerate(ops):
        if tag == "equal":
            size = i2 - i1
            rep.same += size
            rep.ignored += sum(1 for k in range(size) if a[i1 + k] != b[j1 + k])
            head = context if n > 0 else 0                 # unchanged lines shown after the change before
            tail = context if n < len(ops) - 1 else 0      # and before the change after
            if context < 0 or size <= head + tail:
                keep = list(range(size))
            else:
                keep = list(range(head)) + [None] + list(range(size - tail, size))
            for k in keep:
                if k is None:
                    skipped = size - head - tail
                    add(["", f"… {skipped:,} unchanged line{'s' if skipped != 1 else ''} …", "", "", "", ""])
                elif a[i1 + k] == b[j1 + k]:
                    add([i1 + k + 1, a[i1 + k], "=", j1 + k + 1, b[j1 + k], ""])
                else:
                    add([i1 + k + 1, a[i1 + k], "≈", j1 + k + 1, b[j1 + k], "same when case/spaces are ignored"])
            continue
        pairs = min(i2 - i1, j2 - j1) if tag == "replace" else 0
        for k in range(pairs):
            rep.changed += 1
            add([i1 + k + 1, a[i1 + k], "~", j1 + k + 1, b[j1 + k], word_changes(a[i1 + k], b[j1 + k])])
        for i in range(i1 + pairs, i2):
            rep.removed += 1
            add([i + 1, a[i], "-", "", "", "only in the first file"])
        for j in range(j1 + pairs, j2):
            rep.added += 1
            add(["", "", "+", j + 1, b[j], "only in the second file"])
    return rep


def similarity(rep: Report, a_len: int, b_len: int) -> float:
    """Share of lines the two files have in common: 2 x same / (lines in A + lines in B), as a percentage."""
    if a_len + b_len == 0:
        return 100.0
    return 200.0 * rep.same / (a_len + b_len)


def raw_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as e:
        fail(f"Could not read {path.name} ({e.strerror or e}).")


def first_byte_difference(x: bytes, y: bytes) -> int | None:
    """0-based offset of the first byte that differs (or where the shorter file ends), None when identical."""
    for i, (p, q) in enumerate(zip(x, y)):
        if p != q:
            return i
    return None if len(x) == len(y) else min(len(x), len(y))


# ---------- saving ----------

def unified(a: Doc, b: Doc, context: int) -> str:
    n = 10 ** 9 if context < 0 else context
    lines = difflib.unified_diff(a.lines, b.lines, a.path.name, b.path.name, n=n, lineterm="")
    return "\n".join(lines) + "\n"


def html_page(a: Doc, b: Doc, rep: Report) -> str:
    colors = {"~": "#fff3c4", "-": "#ffd7d5", "+": "#d4f4dd", "≈": "#eef"}
    body = []
    for la, ta, mark, lb, tb, what in rep.rows:
        bg = colors.get(mark, "")
        style = f' style="background:{bg}"' if bg else ""
        body.append(f"<tr{style}><td class=n>{la}</td><td>{html.escape(str(ta))}</td><td class=m>{html.escape(mark)}</td>"
                    f"<td class=n>{lb}</td><td>{html.escape(str(tb))}</td><td class=w>{html.escape(what)}</td></tr>")
    return ("<!DOCTYPE html><html><head><meta charset=utf-8><title>"
            f"{html.escape(a.path.name)} vs {html.escape(b.path.name)}</title><style>"
            "body{font-family:Segoe UI,Arial,sans-serif;margin:16px}table{border-collapse:collapse;width:100%}"
            "td,th{border:1px solid #ddd;padding:2px 6px;vertical-align:top;white-space:pre-wrap;"
            "font-family:Consolas,monospace;font-size:13px}td.n{color:#888;text-align:right;width:3em}"
            "td.m{text-align:center;width:1.5em}td.w{font-family:Segoe UI,Arial,sans-serif;color:#555}</style>"
            f"</head><body><h2>{html.escape(a.path.name)} vs {html.escape(b.path.name)}</h2>"
            f"<p>{rep.same:,} same, {rep.changed:,} changed, {rep.removed:,} removed, {rep.added:,} added.</p>"
            f"<table><tr><th>#</th><th>{html.escape(str(a.path))}</th><th></th><th>#</th>"
            f"<th>{html.escape(str(b.path))}</th><th>What changed</th></tr>" + "\n".join(body)
            + "</table></body></html>\n")
