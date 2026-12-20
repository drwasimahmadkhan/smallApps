"""JSON Viewer core: parse a JSON (or JSON Lines) file and list it as an indented tree, a branch at a time."""
from __future__ import annotations

import codecs
import json
import re
from pathlib import Path

from smallapps_win.spec import fail

MAX_MB = 100  # parsed JSON takes several times its file size in memory
PREVIEW = 120
IDENT = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*\Z")


class JNum(str):
    """A number kept exactly as written in the file (1.10 stays 1.10, 40-digit ids keep every digit)."""


class Loaded:
    def __init__(self, data, lines: bool, duplicates: int, nonstandard: int, encoding: str):
        self.data, self.lines, self.duplicates, self.nonstandard, self.encoding = data, lines, duplicates, nonstandard, encoding


def decode(raw: bytes) -> tuple[str, str]:
    """Text of a JSON file and the encoding used. JSON should be UTF-8; Notepad's UTF-16 ('Unicode') also works."""
    if raw.startswith(codecs.BOM_UTF8):
        return raw[3:].decode("utf-8", errors="replace"), "UTF-8 with BOM"
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16", errors="replace"), "UTF-16"
    try:
        return raw.decode("utf-8"), "UTF-8"
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace"), "Windows-1252 (not UTF-8)"


def parse(text: str) -> Loaded:
    """Parse JSON; if the file is several JSON values one per line (JSON Lines / NDJSON), read it as a list."""
    counts = {"dup": 0, "nan": 0}

    def pairs(items):
        d = {}
        for k, v in items:
            if k in d:
                counts["dup"] += 1
            d[k] = v
        return d

    def constant(name):
        counts["nan"] += 1
        return JNum(name)

    def loads(s):
        return json.loads(s, object_pairs_hook=pairs, parse_int=JNum, parse_float=JNum, parse_constant=constant)

    if not text.strip():
        fail("The file is empty, so there is no JSON to show.")
    try:
        try:
            return Loaded(loads(text), False, counts["dup"], counts["nan"], "")
        except json.JSONDecodeError as e:
            if not e.msg.startswith("Extra data"):
                fail(_where(text, e))
            values = []
            for no, line in enumerate(text.splitlines(), 1):
                if not line.strip():
                    continue
                try:
                    values.append(loads(line))
                except json.JSONDecodeError as e2:
                    fail(f"Line {no} is not valid JSON ({e2.msg}, column {e2.colno}). The file has more than one "
                         "JSON value, so each line must be one complete value (JSON Lines).")
            return Loaded(values, True, counts["dup"], counts["nan"], "")
    except RecursionError:
        fail("The JSON is nested too deeply to show (more than about 900 levels).")


def _where(text: str, e: json.JSONDecodeError) -> str:
    line = text.splitlines()[e.lineno - 1] if e.lineno - 1 < len(text.splitlines()) else ""
    start = max(0, e.colno - 40)
    snippet = line[start:e.colno + 20].strip()
    return f"Not valid JSON: {e.msg} at line {e.lineno}, column {e.colno}." + (f" Near: {snippet}" if snippet else "")


def load(path: Path, max_mb: float = MAX_MB) -> Loaded:
    if not path.is_file():
        fail(f"File not found: {path}")
    size = path.stat().st_size
    if size > max_mb * 1024 * 1024:
        fail(f"The file is {size / 1024 / 1024:,.0f} MB; this viewer opens files up to {max_mb:g} MB.")
    try:
        raw = path.read_bytes()
    except OSError as e:
        fail(f"Could not read {path.name}: {e.strerror or e}")
    text, enc = decode(raw)
    res = parse(text)
    res.encoding = enc
    return res


def kind(v) -> str:
    if isinstance(v, dict):
        return "object"
    if isinstance(v, list):
        return "array"
    if isinstance(v, str) and not isinstance(v, JNum):
        return "string"
    if isinstance(v, JNum):
        return "number"
    if isinstance(v, bool):
        return "boolean"
    return "null"


def preview(v) -> str:
    k = kind(v)
    if k == "object":
        return f"{{{len(v)} key{'s' if len(v) != 1 else ''}}}"
    if k == "array":
        return f"[{len(v)} item{'s' if len(v) != 1 else ''}]"
    if k == "string":
        s = json.dumps(v[:PREVIEW], ensure_ascii=False)  # cut first: a 50 MB string is not copied whole
        return s if len(v) <= PREVIEW and len(s) <= PREVIEW + 20 else s[:PREVIEW - 1] + "…\""
    if k == "number":
        return str(v)
    if k == "boolean":
        return "true" if v else "false"
    return "null"


def key_part(key) -> str:
    if isinstance(key, int):
        return f"[{key}]"
    return f".{key}" if IDENT.match(key) else "[" + json.dumps(key, ensure_ascii=False) + "]"


TOKEN = re.compile(r'\s*(?:\.\s*([A-Za-z_$][A-Za-z0-9_$]*)|\[\s*(-?\d+)\s*\]|\[\s*("(?:[^"\\]|\\.)*")\s*\]|([A-Za-z_$][A-Za-z0-9_$]*))')


def parse_path(text: str) -> list:
    """'$.items[2].name', 'items[2]["full name"]' -> ['items', 2, 'name']. Blank or '$' -> the whole file."""
    s = (text or "").strip()
    if s.startswith("$"):
        s = s[1:]
    out, pos, first = [], 0, True
    while pos < len(s):
        m = TOKEN.match(s, pos)
        if not m or (m.group(4) and not first):
            fail(f'Cannot read the path at "{s[pos:pos + 20]}". Use forms like items[0].name or ["full name"].')
        if m.group(1) or m.group(4):
            out.append(m.group(1) or m.group(4))
        elif m.group(2) is not None:
            out.append(int(m.group(2)))
        else:
            out.append(json.loads(m.group(3)))
        pos, first = m.end(), False
        while pos < len(s) and s[pos].isspace():
            pos += 1
    return out


def fmt_path(parts) -> str:
    return "$" + "".join(key_part(p) for p in parts)


def resolve(data, parts: list):
    """The value at `parts`, and the path with negative indexes ([-1] = last item) turned into real ones."""
    node, parts = data, list(parts)
    for i, p in enumerate(parts):
        here = fmt_path(parts[:i]) if i else "the top level"
        if isinstance(p, int):
            if not isinstance(node, list):
                fail(f"{fmt_path(parts[:i + 1])} does not exist: {here} is {kind(node)}, not an array.")
            if not -len(node) <= p < len(node):
                fail(f"{fmt_path(parts[:i + 1])} does not exist: {here} has {len(node)} item(s), numbered 0 to {len(node) - 1}.")
            parts[i] = p % len(node)
            node = node[p]
        else:
            if not isinstance(node, dict):
                fail(f"{fmt_path(parts[:i + 1])} does not exist: {here} is {kind(node)}, not an object.")
            if p not in node:
                fail(f'{fmt_path(parts[:i + 1])} does not exist: {here} has no key "{p}".')
            node = node[p]
    return node, parts


def children(v):
    if isinstance(v, dict):
        return list(v.items())
    if isinstance(v, list):
        return list(enumerate(v))
    return []


def stats(data) -> tuple[int, int]:
    """(number of values in the document, deepest nesting level; the top value is level 0)."""
    count = deepest = 0
    stack = [(data, 0)]
    while stack:
        v, d = stack.pop()
        count += 1
        deepest = max(deepest, d)
        if isinstance(v, (dict, list)):
            stack.extend((c, d + 1) for _, c in children(v))
    return count, deepest


def tree(node, base: list, depth: int, max_rows: int) -> tuple[list[list[str]], bool]:
    """Rows [path, indented key, type, value] in document order, `depth` levels below the start."""
    rows: list[list[str]] = []
    label = fmt_path(base) if base else "$"
    stack = [(label if not base else _name(base[-1]), node, base, 0)]
    while stack:
        name, v, path, d = stack.pop()
        if len(rows) >= max_rows:
            return rows, True
        rows.append([fmt_path(path), "    " * d + name, kind(v), preview(v)])
        if d < depth:
            stack.extend((_name(k), c, path + [k], d + 1) for k, c in reversed(children(v)))
    return rows, False


def _name(key) -> str:
    return f"[{key}]" if isinstance(key, int) else str(key)


def search(node, base: list, text: str, max_rows: int) -> tuple[list[list[str]], int]:
    """Values whose key or value contains `text` (any case), anywhere below the start. Returns rows and total hits."""
    needle = text.casefold()
    rows, hits = [], 0
    stack = [(node, base)]
    while stack:
        v, path = stack.pop()
        key = path[-1] if path else None
        k = kind(v)
        own = "" if k in ("object", "array") else (str(v) if k in ("string", "number") else preview(v))
        if (key is not None and needle in str(key).casefold()) or (own and needle in own.casefold()):
            hits += 1
            if len(rows) < max_rows:
                rows.append([fmt_path(path), _name(key) if key is not None else "$", k, preview(v)])
        stack.extend((c, path + [kk]) for kk, c in reversed(children(v)))
    return rows, hits
