"""Markdown to PDF core: Markdown notes typeset as a tidy PDF with the PDF's built-in fonts.

Supported Markdown: # headings (and === / --- underlined ones), paragraphs, **bold**, *italic*, ***both***,
`code`, ~~strike~~ (shown as plain text), [links](url) (the address is printed after the text), images
(their alt text is shown, the picture is not), bullet, numbered and task lists (nested by indenting),
> quotes, fenced and indented code blocks, horizontal rules, pipe tables, and hard line breaks (two spaces
or a backslash at the end of a line). Headings become PDF bookmarks.

The built-in PDF fonts (Helvetica, Courier) only have Western European letters (Windows-1252). A few common
symbols are swapped for look-alikes (-> for an arrow); any other character (Urdu, Chinese, emoji) is either
refused with its line number or, if chosen, printed as ?.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.files import output_file, remove_partial, split_paths, write_error_message
from smallapps_win.spec import Result, fail, number

PAGES = {"A4": (595.28, 841.89), "Letter": (612.0, 792.0)}
ODD = ["Stop and show where they are", "Print them as ?"]
MAX_BYTES = 5 * 1024 * 1024
MAX_FILES = 200
MAX_PAGES = 2000
SUFFIXES = (".md", ".markdown", ".mdown", ".txt")

# Advance widths (1/1000 em) of printable ASCII 32..126 from the standard Adobe AFM files.
_HELV = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
         556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
         1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
         667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
         333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
         556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_BOLD = [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
         556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
         975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
         667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
         333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
         611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]
_EXTRA = {"\u2022": 350, "\u2013": 556, "\u2014": 1000, "\u2018": 222, "\u2019": 222, "\u201c": 333,
          "\u201d": 333, "\u2026": 1000, "\u00a0": 278, "\u00b7": 278}
# Symbols outside Windows-1252 that have a plain look-alike.
SWAP = {"\u2192": "->", "\u2190": "<-", "\u2194": "<->", "\u21d2": "=>", "\u2264": "<=", "\u2265": ">=",
        "\u2260": "!=", "\u2248": "~", "\u2212": "-", "\u2713": "v", "\u2714": "v", "\u2717": "x", "\u2718": "x",
        "\u2610": "[ ]", "\u2611": "[x]", "\u2612": "[x]", "\u00a0": " ", "\u200b": "", "\ufeff": "",
        "\u2011": "-", "\u2010": "-", "\u2009": " ", "\u202f": " "}
# fonts: R regular, B bold, I italic, BI bold italic, C code
FONTS = {"R": "Helvetica", "B": "Helvetica-Bold", "I": "Helvetica-Oblique", "BI": "Helvetica-BoldOblique",
         "C": "Courier"}
FONT_ID = {"R": 1, "B": 2, "I": 3, "BI": 4, "C": 5}


def width(s: str, font: str, size: float) -> float:
    if font == "C":
        return 600 * len(s) * size / 1000
    table = _BOLD if font in ("B", "BI") else _HELV
    total = 0
    for ch in s:
        o = ord(ch)
        total += table[o - 32] if 32 <= o <= 126 else _EXTRA.get(ch, 556)
    return total * size / 1000


# ---------- reading Markdown into blocks ----------

@dataclass
class Block:
    kind: str                      # heading, para, code, rule, quote, list, table
    text: str = ""
    level: int = 0
    children: list = field(default_factory=list)   # quote: blocks; list: items (each a list of blocks)
    ordered: bool = False
    start: int = 1
    rows: list = field(default_factory=list)
    aligns: list = field(default_factory=list)
    marks: list = field(default_factory=list)      # list items: '[ ]', '[x]' or ''


_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*([^`]*)$")
_ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
_HR = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_QUOTE = re.compile(r"^ {0,3}> ?(.*)$")
_ITEM = re.compile(r"^( *)([-*+]|\d{1,9}[.)])(?:[ \t]+(.*))?$")
_SEP = re.compile(r"^\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)*\|?\s*$")


def _cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def _starts_block(line: str) -> bool:
    return bool(_FENCE.match(line) or _ATX.match(line) or _HR.match(line) or _QUOTE.match(line)
                or re.match(r"^ {0,3}([-*+]|1[.)])[ \t]+\S", line))


def parse(lines: list[str]) -> list[Block]:
    out: list[Block] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        m = _FENCE.match(line)
        if m:
            fence = m[1]
            body = []
            i += 1
            while i < n and not re.match(r"^ {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}\s*$", lines[i]):
                body.append(lines[i])
                i += 1
            i += 1
            out.append(Block("code", "\n".join(body)))
            continue
        m = _ATX.match(line)
        if m:
            out.append(Block("heading", (m[2] or "").strip(), level=len(m[1])))
            i += 1
            continue
        if _HR.match(line):
            out.append(Block("rule"))
            i += 1
            continue
        if _QUOTE.match(line):
            inner = []
            while i < n and lines[i].strip() and (_QUOTE.match(lines[i]) or not _starts_block(lines[i])):
                q = _QUOTE.match(lines[i])
                inner.append(q[1] if q else lines[i])
                i += 1
            out.append(Block("quote", children=parse(inner)))
            continue
        m = _ITEM.match(line)
        if m and (m[3] or "").strip() != "" or (m and i + 1 < n and lines[i + 1].startswith(" " * (len(m[1]) + 2))):
            indent = len(m[1])
            ordered = m[2][0].isdigit()
            blk = Block("list", ordered=ordered, start=int(m[2][:-1]) if ordered else 1)
            while i < n:
                m = _ITEM.match(lines[i])
                if not m or len(m[1]) != indent or m[2][0].isdigit() != ordered:
                    break
                content_indent = indent + len(m[2]) + 1
                body = [m[3] or ""]
                i += 1
                while i < n:
                    ln = lines[i]
                    if not ln.strip():
                        nxt = next((x for x in lines[i + 1:] if x.strip()), None)
                        if nxt is not None and len(nxt) - len(nxt.lstrip(" ")) >= content_indent:
                            body.append("")
                            i += 1
                            continue
                        break
                    lead = len(ln) - len(ln.lstrip(" "))
                    mi = _ITEM.match(ln)
                    if lead >= content_indent or (lead > indent and mi):
                        body.append(ln[min(lead, content_indent):])
                    elif mi or _starts_block(ln):
                        break
                    else:
                        body.append(ln.strip())        # a lazy continuation line
                    i += 1
                mark = ""
                t = re.match(r"^\[([ xX])\][ \t]+(.*)$", body[0])
                if t:
                    mark = "[x]" if t[1] in "xX" else "[ ]"
                    body[0] = t[2]
                blk.children.append(parse(body))
                blk.marks.append(mark)
                while i < n and not lines[i].strip():
                    nxt = next((x for x in lines[i:] if x.strip()), "")
                    mm = _ITEM.match(nxt)
                    if mm and len(mm[1]) == indent:
                        i += 1
                    else:
                        break
            out.append(blk)
            continue
        if "|" in line and i + 1 < n and _SEP.match(lines[i + 1]) and "-" in lines[i + 1]:
            head = _cells(line)
            aligns = []
            for c in _cells(lines[i + 1]):
                aligns.append("center" if c.startswith(":") and c.endswith(":") else "right" if c.endswith(":") else "left")
            rows = [head]
            i += 2
            while i < n and lines[i].strip() and "|" in lines[i]:
                rows.append(_cells(lines[i]))
                i += 1
            cols = len(head)
            rows = [(r + [""] * cols)[:cols] for r in rows]
            out.append(Block("table", rows=rows, aligns=(aligns + ["left"] * cols)[:cols]))
            continue
        if line.startswith("    "):
            body = []
            while i < n and (lines[i].startswith("    ") or not lines[i].strip()):
                body.append(lines[i][4:])
                i += 1
            while body and not body[-1].strip():
                body.pop()
            out.append(Block("code", "\n".join(body)))
            continue
        para = [line]
        i += 1
        while i < n and lines[i].strip() and not _starts_block(lines[i]):
            if re.match(r"^ {0,3}=+\s*$", lines[i]):
                break
            if "|" in lines[i] and i + 1 < n and _SEP.match(lines[i + 1]):
                break
            para.append(lines[i])
            i += 1
        if i < n and re.match(r"^ {0,3}(=+|-+)\s*$", lines[i]) and lines[i].strip():
            out.append(Block("heading", " ".join(p.strip() for p in para), level=1 if "=" in lines[i] else 2))
            i += 1
            continue
        out.append(Block("para", "\n".join(para)))
    return out


# ---------- inline text: runs of (text, font) ----------

_ESC = "\\`*_{}[]()#+-.!|~<>"
_INLINE = re.compile(
    r"(?P<code>(?P<tick>`+)(?P<cbody>.+?)(?P=tick))"
    r"|(?P<img>!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]*)(?:\s+\"[^\"]*\")?\))"
    r"|(?P<link>\[(?P<ltext>[^\]]+)\]\((?P<url>[^)\s]*)(?:\s+\"[^\"]*\")?\))"
    r"|(?P<auto><(?P<aurl>(?:https?://|mailto:)[^>\s]+)>)"
    r"|(?P<bi>(?P<bid>\*\*\*|___)(?=\S)(?P<bibody>.+?)(?<=\S)(?P=bid))"
    r"|(?P<b>(?P<bd>\*\*|__)(?=\S)(?P<bbody>.+?)(?<=\S)(?P=bd))"
    r"|(?P<i>\*(?=[^\s*])(?P<ibody>.+?)(?<=[^\s*])\*|(?<![A-Za-z0-9])_(?=\S)(?P<ubody>.+?)(?<=\S)_(?![A-Za-z0-9]))"
    r"|(?P<s>~~(?=\S)(?P<sbody>.+?)(?<=\S)~~)")


def _protect(s: str) -> str:
    return re.sub(r"\\([" + re.escape(_ESC) + "])", lambda m: chr(0xE000 + ord(m[1])), s)


def _restore(s: str) -> str:
    return re.sub("[\ue000-\ue0ff]", lambda m: chr(ord(m[0]) - 0xE000), s)


def _style(bold: bool, italic: bool) -> str:
    return "BI" if bold and italic else "B" if bold else "I" if italic else "R"


def inline(s: str, bold: bool = False, italic: bool = False) -> list[tuple[str, str]]:
    runs: list[tuple[str, str]] = []
    pos = 0
    for m in _INLINE.finditer(s):
        if m.start() > pos:
            runs.append((_restore(s[pos:m.start()]), _style(bold, italic)))
        if m["code"]:
            runs.append((_restore(m["cbody"].strip()), "C"))
        elif m["img"]:
            runs.append((f"[image: {_restore(m['alt']) or 'picture'}]", _style(bold, True)))
        elif m["link"]:
            runs += inline(m["ltext"], bold, italic)
            url = _restore(m["url"])
            if url and url != _restore(m["ltext"]) and not url.startswith("#"):
                runs.append((f" ({url})", _style(bold, italic)))
        elif m["auto"]:
            runs.append((_restore(m["aurl"]), _style(bold, italic)))
        elif m["bi"]:
            runs += inline(m["bibody"], True, True)
        elif m["b"]:
            runs += inline(m["bbody"], True, italic)
        elif m["i"]:
            runs += inline(m["ibody"] or m["ubody"], bold, True)
        else:
            runs += inline(m["sbody"], bold, italic)
        pos = m.end()
    if pos < len(s):
        runs.append((_restore(s[pos:]), _style(bold, italic)))
    return [r for r in runs if r[0]]


def para_runs(text: str) -> list[tuple[str, str]]:
    """Paragraph lines joined by spaces; a line ending in two spaces or \\ keeps its line break."""
    lines = text.split("\n")
    out = []
    for k, ln in enumerate(lines):
        hard = ln.endswith("  ") or ln.endswith("\\")
        ln = ln.rstrip()
        if ln.endswith("\\") and not ln.endswith("\\\\"):
            ln = ln[:-1]
        out.append(ln.strip())
        if k < len(lines) - 1:
            out.append("\n" if hard else " ")
    return inline(_protect("".join(out)))


# ---------- laying out lines on pages ----------

class Page:
    def __init__(self):
        self.ops: list[bytes] = []

    def text(self, x: float, y: float, s: str, font: str, size: float, gray: float = 0.0) -> None:
        if s:
            self.ops.append(f"{gray:.2f} g BT /F{FONT_ID[font]} {size:.2f} Tf {x:.2f} {y:.2f} Td (".encode()
                            + _esc(s) + b") Tj ET")

    def line(self, x1, y1, x2, y2, w=0.6, gray=0.6) -> None:
        self.ops.append(f"{gray:.2f} G {w:.2f} w {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S".encode())

    def box(self, x, y, w, h, gray=0.94) -> None:
        self.ops.append(f"{gray:.2f} g {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f".encode())


def _esc(s: str) -> bytes:
    return s.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def wrap_runs(runs: list[tuple[str, str]], maxw: float, size: float) -> list[list[tuple[str, str, float]]]:
    """Lines of (text, font, x offset)."""
    pieces: list[tuple[str, str]] = []   # words with their trailing space kept, and '\n' for forced breaks
    for text, font in runs:
        for part in re.split(r"(\n| )", text):
            if part:
                pieces.append((part, font))
    lines: list[list[tuple[str, str, float]]] = [[]]
    x = 0.0
    for part, font in pieces:
        if part == "\n":
            lines.append([])
            x = 0.0
            continue
        if part == " ":
            if lines[-1]:
                w = width(" ", font, size)
                lines[-1].append((" ", font, x))
                x += w
            continue
        w = width(part, font, size)
        if x + w > maxw and lines[-1]:
            while lines[-1] and lines[-1][-1][0] == " ":
                lines[-1].pop()
            lines.append([])
            x = 0.0
        while w > maxw:                      # one word longer than the line: cut it
            cut = len(part)
            while cut > 1 and width(part[:cut], font, size) > maxw:
                cut -= 1
            lines[-1].append((part[:cut], font, x))
            lines.append([])
            part = part[cut:]
            x = 0.0
            w = width(part, font, size)
        lines[-1].append((part, font, x))
        x += w
    for ln in lines:
        while ln and ln[-1][0] == " ":
            ln.pop()
    return lines if any(lines) else []


class Writer:
    def __init__(self, page_size: tuple[float, float], size: float, title: str):
        self.W, self.H = page_size
        self.size = size
        self.margin = 56.0
        self.pages: list[Page] = []
        self.marks: list[tuple[int, str, int, float]] = []   # level, title, page index, y
        self.title = title
        self.new_page()

    def new_page(self) -> None:
        if len(self.pages) >= MAX_PAGES:
            fail(f"The PDF would have more than {MAX_PAGES} pages. Split the notes into smaller files.")
        self.pages.append(Page())
        self.y = self.H - self.margin

    @property
    def page(self) -> Page:
        return self.pages[-1]

    def need(self, h: float) -> None:
        if self.y - h < self.margin + 10 and self.y < self.H - self.margin - 1:
            self.new_page()

    def lines(self, runs, x0: float, maxw: float, size: float, lead: float, gray: float = 0.0) -> None:
        for ln in wrap_runs(runs, maxw, size):
            self.need(lead)
            self.y -= lead
            for text, font, dx in ln:
                self.page.text(x0 + dx, self.y + (lead - size) * 0.5, text, font, size, gray)


HEAD = {1: 2.0, 2: 1.6, 3: 1.3, 4: 1.15, 5: 1.0, 6: 0.95}


def render(blocks: list[Block], w: Writer, x0: float, maxw: float, depth: int = 0) -> None:
    size = w.size
    lead = size * 1.45
    for bi, b in enumerate(blocks):
        if b.kind == "heading":
            hs = size * HEAD[b.level]
            runs = [(t, "B" if f == "R" else "BI" if f == "I" else f) for t, f in inline(_protect(b.text))] or [(" ", "B")]
            w.need(hs * 1.4 + lead * 3)       # keep a heading with the text under it
            w.y -= hs * 0.6 if w.y < w.H - w.margin - 1 else 0
            w.marks.append((b.level, "".join(t for t, _ in runs).strip() or "(heading)", len(w.pages) - 1, w.y))
            w.lines(runs, x0, maxw, hs, hs * 1.3)
            if b.level <= 2:
                w.y -= 3
                w.page.line(x0, w.y, x0 + maxw, w.y, 0.5 if b.level == 2 else 0.9, 0.75)
            w.y -= size * 0.5
        elif b.kind == "para":
            w.lines(para_runs(b.text), x0, maxw, size, lead)
            w.y -= size * 0.6
        elif b.kind == "rule":
            w.need(size)
            w.y -= size * 0.6
            w.page.line(x0, w.y, x0 + maxw, w.y, 0.8, 0.6)
            w.y -= size * 0.6
        elif b.kind == "code":
            cs = size * 0.9
            cl = cs * 1.35
            per_line = max(10, int((maxw - 12) * 1000 // (600 * cs)))
            rows = []
            for ln in b.text.split("\n"):
                ln = ln.replace("\t", "    ")
                rows += [ln[k:k + int(per_line)] for k in range(0, max(len(ln), 1), int(per_line))] or [""]
            for k, ln in enumerate(rows):
                w.need(cl)
                w.y -= cl
                w.page.box(x0, w.y - 2, maxw, cl + (2 if k else 6), 0.94)
                w.page.text(x0 + 6, w.y + (cl - cs) * 0.5, ln, "C", cs, 0.1)
            w.y -= size * 0.9
        elif b.kind == "quote":
            start_page, start_y = len(w.pages), w.y
            render(b.children, w, x0 + 16, maxw - 16, depth + 1)
            end_y = w.y + size * 0.4
            if len(w.pages) == start_page:
                w.page.line(x0 + 4, start_y, x0 + 4, end_y, 2.5, 0.75)
            else:
                w.page.line(x0 + 4, w.H - w.margin, x0 + 4, end_y, 2.5, 0.75)
        elif b.kind == "list":
            for k, item in enumerate(b.children):
                label = f"{b.start + k}." if b.ordered else ("\u2022" if depth % 2 == 0 else "-")
                if b.marks[k]:
                    label = b.marks[k] if not b.ordered else label + " " + b.marks[k]
                indent = max(18.0, width(label, "R", size) + 8)
                w.need(lead)
                # the label goes on the first line of the item (drawn first, so copied text reads in order)
                w.page.text(x0 + 2, w.y - lead + (lead - size) * 0.5, label, "R", size)
                if item and item[0].kind == "para":
                    w.lines(para_runs(item[0].text), x0 + indent, maxw - indent, size, lead)
                    rest = item[1:]
                else:
                    rest = item
                    w.y -= lead
                if rest:
                    w.y -= size * 0.3
                    render(rest, w, x0 + indent, maxw - indent, depth + 1)
                    w.y += size * 0.3
                w.y -= size * 0.15
            w.y -= size * 0.45
        elif b.kind == "table":
            render_table(b, w, x0, maxw)
        if w.y < w.margin:
            w.new_page()


def render_table(b: Block, w: Writer, x0: float, maxw: float) -> None:
    size = w.size * 0.92
    lead = size * 1.35
    cols = len(b.rows[0])
    cells = [[inline(_protect(c)) for c in row] for row in b.rows]
    natural = [max(max(width("".join(t for t, _ in c), "B" if r == 0 else "R", size) for c in [row[j]]) + 10
                   for r, row in enumerate(cells)) for j in range(cols)]
    natural = [max(30.0, n) for n in natural]
    total = sum(natural)
    widths = natural if total <= maxw else [max(24.0, maxw * n / total) for n in natural]
    scale = min(1.0, maxw / sum(widths))
    widths = [x * scale for x in widths]

    def row_lines(r: int):
        out = []
        for j, c in enumerate(cells[r]):
            runs = [(t, "B" if (r == 0 and f == "R") else f) for t, f in c] or [(" ", "R")]
            out.append(wrap_runs(runs, widths[j] - 8, size) or [[]])
        return out

    def draw(r: int, lines) -> None:
        h = max(len(x) for x in lines) * lead + 4
        w.need(h)
        top = w.y
        if r == 0:
            w.page.box(x0, top - h, sum(widths), h, 0.9)
        x = x0
        for j, ls in enumerate(lines):
            for k, ln in enumerate(ls):
                lw = (ln[-1][2] + width(ln[-1][0], ln[-1][1], size)) if ln else 0
                cw = widths[j] - 8
                off = (cw - lw) if b.aligns[j] == "right" else (cw - lw) / 2 if b.aligns[j] == "center" else 0
                for text, font, dx in ln:
                    w.page.text(x + 4 + off + dx, top - 2 - lead * (k + 1) + (lead - size) * 0.5, text, font, size)
            x += widths[j]
        w.page.line(x0, top - h, x0 + sum(widths), top - h, 0.4, 0.7)
        w.y = top - h

    head = row_lines(0)
    w.need(lead * 3)
    w.page.line(x0, w.y, x0 + sum(widths), w.y, 0.4, 0.7)
    draw(0, head)
    for r in range(1, len(cells)):
        lines = row_lines(r)
        h = max(len(x) for x in lines) * lead + 4
        if w.y - h < w.margin + 10:
            w.new_page()
            w.page.line(x0, w.y, x0 + sum(widths), w.y, 0.4, 0.7)
            draw(0, head)                     # the header again on the new page
        draw(r, lines)
    w.y -= w.size * 0.8


# ---------- the PDF file ----------

def _pdf_string(s: str) -> bytes:
    return b"<FEFF" + s.encode("utf-16-be").hex().upper().encode() + b">"


def write_pdf(w: Writer, out: Path, page_numbers: bool) -> None:
    n = len(w.pages)
    if page_numbers:
        for i, p in enumerate(w.pages, 1):
            t = f"Page {i} of {n}"
            p.text(w.W / 2 - width(t, "R", 8) / 2, w.margin / 2, t, "R", 8, 0.5)
    objs: list[bytes] = [b"", b""]          # 1 catalog, 2 pages
    font_ids = {}
    for k, name in FONTS.items():
        objs.append(f"<< /Type /Font /Subtype /Type1 /BaseFont /{name} /Encoding /WinAnsiEncoding >>".encode())
        font_ids[k] = len(objs)
    res = "<< /Font << " + " ".join(f"/F{FONT_ID[k]} {font_ids[k]} 0 R" for k in FONTS) + " >> >>"
    page_ids = []
    for p in w.pages:
        stream = b"\n".join(p.ops)
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w.W} {w.H}] /Resources {res} "
                    f"/Contents {len(objs)} 0 R >>".encode())
        page_ids.append(len(objs))
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in page_ids)}] /Count {n} >>".encode()
    catalog = "<< /Type /Catalog /Pages 2 0 R"
    if w.marks:
        # bookmarks nested by heading level
        nodes = [{"title": t, "page": pg, "y": y, "level": lv, "kids": []} for lv, t, pg, y in w.marks]
        root = {"kids": [], "level": 0}
        stack = [root]
        for nd in nodes:
            while stack[-1]["level"] >= nd["level"]:
                stack.pop()
            stack[-1]["kids"].append(nd)
            stack.append(nd)
        objs.append(b"")
        root["id"] = len(objs)
        order = []

        def assign(nd):
            for kid in nd["kids"]:
                objs.append(b"")
                kid["id"] = len(objs)
                order.append((kid, nd))
                assign(kid)
        assign(root)

        def count(nd):
            return sum(1 + count(k) for k in nd["kids"])
        for kid, parent in order:
            sib = parent["kids"]
            k = sib.index(kid)
            d = [f"/Title ".encode() + _pdf_string(kid["title"][:200]),
                 f"/Parent {parent['id']} 0 R".encode(),
                 f"/Dest [{page_ids[kid['page']]} 0 R /XYZ 0 {kid['y'] + 20:.2f} 0]".encode()]
            if k > 0:
                d.append(f"/Prev {sib[k - 1]['id']} 0 R".encode())
            if k < len(sib) - 1:
                d.append(f"/Next {sib[k + 1]['id']} 0 R".encode())
            if kid["kids"]:
                d.append(f"/First {kid['kids'][0]['id']} 0 R /Last {kid['kids'][-1]['id']} 0 R "
                         f"/Count {count(kid)}".encode())
            objs[kid["id"] - 1] = b"<< " + b" ".join(d) + b" >>"
        objs[root["id"] - 1] = (f"<< /Type /Outlines /First {root['kids'][0]['id']} 0 R /Last {root['kids'][-1]['id']} 0 R "
                                f"/Count {count(root)} >>").encode()
        catalog += f" /Outlines {root['id']} 0 R /PageMode /UseOutlines"
    objs[0] = (catalog + " >>").encode()
    objs.append(b"<< /Title " + _pdf_string(w.title) + b" /Producer (smallApps Markdown to PDF) >>")
    info = len(objs)
    data = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(data))
        data += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(data)
    data += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    data += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    data += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R /Info {info} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    tmp = out.with_name(out.name + ".part")
    try:
        with open(tmp, "xb") as f:
            f.write(bytes(data))
        tmp.replace(out)
    except FileExistsError:
        fail(f"{tmp.name} is in the way (left from an earlier try). Delete it or choose another name.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(out, e))


# ---------- reading the file ----------

def read_text(p: Path) -> str:
    try:
        if p.stat().st_size > MAX_BYTES:
            fail(f"{p.name} is larger than {MAX_BYTES // (1024 * 1024)} MB, which is too big for notes.")
        raw = p.read_bytes()
    except OSError as e:
        fail(f"{p.name} could not be read ({e.strerror or e}).")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    if b"\x00" in raw[:4096]:
        fail(f"{p.name} is not a text file.")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def fit_letters(text: str, name: str, replace: bool) -> tuple[str, int]:
    """Swap look-alike symbols, then refuse (or replace with ?) what the built-in fonts cannot show."""
    for a, b in SWAP.items():
        text = text.replace(a, b)
    bad = 0
    out_lines = []
    where = []
    for n, ln in enumerate(text.split("\n"), 1):
        chars = []
        for ch in ln:
            try:
                ch.encode("cp1252")
                chars.append(ch)
            except UnicodeEncodeError:
                bad += 1
                chars.append("?")
                if len(where) < 5 and (not where or where[-1][0] != n):
                    where.append((n, ch))
        out_lines.append("".join(chars))
    if bad and not replace:
        spots = ", ".join(f"line {n} ({ch!r})" for n, ch in where)
        fail(f"{name} has {bad} character{'s' if bad != 1 else ''} the PDF's built-in fonts cannot show, first at "
             f"{spots}. The built-in fonts have Western letters only (no Urdu or emoji). Choose 'Print them as ?' "
             "to convert anyway.")
    return "\n".join(out_lines), bad


def convert(src: Path, out: Path, page: str, size: float, replace: bool, page_numbers: bool) -> dict:
    text = read_text(src).replace("\r\n", "\n").replace("\r", "\n")
    text, bad = fit_letters(text, src.name, replace)
    lines = [ln.expandtabs(4) for ln in text.split("\n")]
    blocks = parse(lines)
    if not blocks:
        fail(f"{src.name} is empty, so there is nothing to put in a PDF.")
    title = next((b.text for b in blocks if b.kind == "heading"), src.stem)
    w = Writer(PAGES[page], size, _restore(_protect(title)).replace("*", "").replace("`", "") or src.stem)
    render(blocks, w, w.margin, w.W - 2 * w.margin)
    if not w.pages[-1].ops and len(w.pages) > 1:
        w.pages.pop()
    write_pdf(w, out, page_numbers)
    return {"pages": len(w.pages), "headings": len(w.marks), "replaced": bad}


def run(v: dict) -> Result:
    paths = split_paths(v.get("files"), "Markdown files")
    if len(paths) > MAX_FILES:
        fail(f"Choose at most {MAX_FILES} files at a time.")
    for p in paths:
        if p.suffix.lower() not in SUFFIXES:
            fail(f"{p.name} is not a Markdown file (.md, .markdown or .txt).")
    page = v.get("page") or "A4"
    if page not in PAGES:
        fail("Choose the page size A4 or Letter.")
    size = number(v.get("size") or "", "Text size", minimum=8, maximum=16)
    odd = v.get("odd") or ODD[0]
    if odd not in ODD:
        fail("Choose what to do with characters the PDF fonts cannot show.")
    folder_t = str(v.get("folder") or "").strip().strip('"')
    if folder_t and not Path(folder_t).is_dir():
        fail(f"Folder not found: {folder_t}")
    rows, made = [], []
    for p in paths:
        out = output_file("", (Path(folder_t) if folder_t else p.parent) / (p.stem + ".pdf"), ".pdf")
        info = convert(p, out, page, size, odd == ODD[1], bool(v.get("numbers", True)))
        made.append(out)
        rows.append([p.name, info["pages"], info["headings"], info["replaced"], str(out)])
    pages = sum(r[1] for r in rows)
    replaced = sum(r[3] for r in rows)
    items = [("PDFs made", str(len(made))), ("Pages in all", str(pages)),
             ("Headings made into bookmarks", str(sum(r[2] for r in rows))),
             ("Characters printed as ?", str(replaced)),
             ("Saved as" if len(made) == 1 else "Saved in", str(made[0]) if len(made) == 1 else str(made[0].parent))]
    return Result(items=items, columns=["File", "Pages", "Headings", "Shown as ?", "PDF"], rows=rows,
                  note="Existing PDFs are never replaced: a new name such as notes (2).pdf is used.")
