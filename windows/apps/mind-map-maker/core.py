"""Mind Map Maker core: an indented outline turned into a mind map, saved as files you can open and share.

The outline: the first line is the central idea; every other line is one idea, and indenting a line (spaces
or tabs) makes it a sub-idea of the line above it. Bullets such as "-", "*", "+" or "1." are ignored, so a
list copied from notes or WhatsApp works as it is.

Layout: the main branches are shared between the right and the left of the centre by how many ideas they
hold (the first ones go right, clockwise like most mind-map apps), each branch is drawn as a tree that grows
away from the centre, and a parent sits halfway between its first and last child.

Files: a picture (PNG), a drawing that stays sharp at any size and opens in any web browser (SVG), a FreeMind
file (.mm, which FreeMind, Freeplane, XMind and others can open) and the outline as plain text (.txt). The
.txt or .mm file can be opened in this app again to change the map.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.files import is_write_error, move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.spec import fail

MAX_IDEAS = 400
MAX_DEPTH = 8
MAX_TEXT = 80
MAX_FILE = 2 * 1024 * 1024
BRANCH_COLOURS = ["#e8590c", "#1c7ed6", "#2f9e44", "#ae3ec9", "#f08c00", "#0c8599", "#d6336c", "#5c940d"]
ROOT_FILL = "#1f3a5f"
H_GAP, V_GAP, PAD_X, PAD_Y, MARGIN = 46, 12, 12, 7, 30
SIZES = {0: 22, 1: 16}
SMALL = 13
BULLET = re.compile(r"^(?:[-*+\u2022\u25aa\u25cf]|\d{1,3}[.)])\s+")


@dataclass
class Node:
    text: str
    children: list["Node"] = field(default_factory=list)
    depth: int = 0
    # layout, in points: centre y, left x, size
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    side: int = 1                # +1 right of the centre, -1 left
    colour: str = ROOT_FILL

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()

    def leaves(self) -> int:
        return 1 if not self.children else sum(c.leaves() for c in self.children)


def clean_line(s: str, where: str) -> str:
    t = BULLET.sub("", s.strip())
    t = re.sub(r"^#+\s*", "", t) if t.startswith("#") else t
    t = " ".join(t.split())
    if len(t) > MAX_TEXT:
        fail(f"{where} is too long ({len(t)} characters; at most {MAX_TEXT}). Keep each idea short and put "
             "details in sub-ideas.")
    if any(ord(c) < 32 for c in t):
        fail(f"{where} has a control character in it.")
    return t


def parse_outline(text: str) -> Node:
    lines = str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    root = None
    stack: list[tuple[int, Node]] = []
    count = 0
    for n, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        line = raw.expandtabs(4)
        indent = len(line) - len(line.lstrip(" "))
        t = clean_line(line, f"Line {n}")
        if not t:
            continue
        count += 1
        if count > MAX_IDEAS:
            fail(f"The outline has more than {MAX_IDEAS} ideas. Split it into two maps.")
        if root is None:
            root = Node(t)
            stack = [(-1, root)]
            continue
        while len(stack) > 1 and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        node = Node(t, depth=parent.depth + 1)
        if node.depth > MAX_DEPTH:
            fail(f"Line {n} is {node.depth} levels deep; a mind map stays readable up to {MAX_DEPTH}.")
        parent.children.append(node)
        stack.append((indent, node))
    if root is None:
        fail("Type the outline: the central idea on the first line, then one idea per line, indented under "
             "the idea it belongs to.")
    if not root.children:
        fail("Add at least one idea under the central idea (on the next lines).")
    return root


def read_mm(data: bytes) -> Node:
    """A FreeMind / Freeplane .mm file."""
    import xml.etree.ElementTree as ET

    if b"<!DOCTYPE" in data[:4096] or b"<!ENTITY" in data:
        fail("This .mm file has a document type declaration, which this app does not read.")
    try:
        top = ET.fromstring(data)
    except ET.ParseError as e:
        fail(f"This .mm file could not be read ({e}).")
    first = top.find("node") if top.tag == "map" else None
    if first is None:
        fail("This is not a FreeMind mind map (.mm) file.")
    count = [0]

    def build(el, depth: int) -> Node:
        count[0] += 1
        if count[0] > MAX_IDEAS:
            fail(f"The map has more than {MAX_IDEAS} ideas, more than this app draws.")
        if depth > MAX_DEPTH:
            fail(f"The map is more than {MAX_DEPTH} levels deep.")
        text = el.get("TEXT")
        if text is None:
            rich = el.find("richcontent")
            text = " ".join("".join(rich.itertext()).split()) if rich is not None else ""
        node = Node(clean_line(text or "(no text)", "An idea in the .mm file") or "(no text)", depth=depth)
        node.children = [build(c, depth + 1) for c in el.findall("node")]
        return node

    root = build(first, 0)
    if not root.children:
        fail("The map has only the central idea.")
    return root


def load(text: str, file: str) -> Node:
    f = (file or "").strip().strip('"')
    if f and (text or "").strip():
        fail("Use either the outline box or an outline file, not both. Empty the box to open the file.")
    if f:
        p = Path(f)
        if not p.is_file():
            fail(f"File not found: {p}")
        if p.stat().st_size > MAX_FILE:
            fail(f"{p.name} is too large to be an outline (over 2 MB).")
        data = p.read_bytes()
        if p.suffix.lower() == ".mm":
            return read_mm(data)
        if p.suffix.lower() not in (".txt", ".md", ".markdown"):
            fail(f"{p.name} is not an outline. Open a .txt, .md or FreeMind .mm file.")
        for enc in ("utf-8-sig", "utf-16"):
            try:
                return parse_outline(data.decode(enc))
            except UnicodeDecodeError:
                continue
        return parse_outline(data.decode("cp1252", "replace"))
    return parse_outline(text)


# ---------- layout ----------

class Fonts:
    """Pillow fonts by size; a Windows font when there is one, else Pillow's own scalable font."""

    def __init__(self):
        self.cache: dict[tuple[int, bool], object] = {}

    def get(self, size: int, bold: bool = False):
        k = (size, bold)
        if k not in self.cache:
            from PIL import ImageFont

            names = (["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold else []) + \
                ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"]
            font = None
            for n in names:
                try:
                    font = ImageFont.truetype(n, size)
                    break
                except OSError:
                    continue
            self.cache[k] = font or ImageFont.load_default(size)
        return self.cache[k]

    def size(self, text: str, size: int, bold: bool = False) -> tuple[float, float]:
        f = self.get(size, bold)
        l, t, r, b = f.getbbox(text or " ")
        asc, desc = f.getmetrics()
        return float(r - min(0, l)), float(asc + desc)


def font_size(depth: int) -> int:
    return SIZES.get(depth, SMALL)


def measure(root: Node, fonts: Fonts) -> None:
    for n in root.walk():
        w, h = fonts.size(n.text, font_size(n.depth), n.depth <= 1)
        n.w, n.h = w + 2 * PAD_X, h + 2 * PAD_Y


def split_sides(root: Node) -> tuple[list[Node], list[Node]]:
    """The first branches go right until the right holds at least half the ideas; the rest go left."""
    total = sum(c.leaves() for c in root.children)
    right, left, acc = [], [], 0
    for c in root.children:
        if not right or acc < total / 2:
            right.append(c)
            acc += c.leaves()
        else:
            left.append(c)
    return right, left


def place(node: Node, x_edge: float, top: float, side: int) -> float:
    """Lay out a subtree growing away from the centre; returns the height it takes."""
    node.side = side
    node.x = x_edge if side > 0 else x_edge - node.w
    if not node.children:
        node.y = top + node.h / 2
        return node.h
    child_edge = (node.x + node.w + H_GAP) if side > 0 else (node.x - H_GAP)
    y = top
    for i, c in enumerate(node.children):
        if i:
            y += V_GAP
        y += place(c, child_edge, y, side)
    span = y - top
    node.y = (node.children[0].y + node.children[-1].y) / 2
    if span < node.h:                         # a tall parent over short children: centre the children on it
        shift = (node.h - span) / 2
        for c in node.children:
            for d in c.walk():
                d.y += shift
        node.y = top + node.h / 2
        span = node.h
    return span


def lay_out(root: Node, fonts: Fonts | None = None) -> tuple[float, float]:
    """Place every node; returns the drawing's (width, height). Coordinates start at (0, 0)."""
    fonts = fonts or Fonts()
    measure(root, fonts)
    right, left = split_sides(root)
    for i, c in enumerate(root.children):
        for d in c.walk():
            d.colour = BRANCH_COLOURS[i % len(BRANCH_COLOURS)]
    root.x, root.y = -root.w / 2, 0.0
    for group, side in ((right, 1), (left, -1)):
        if not group:
            continue
        edge = root.w / 2 + H_GAP * 1.5 if side > 0 else -root.w / 2 - H_GAP * 1.5
        heights, y = [], 0.0
        for i, c in enumerate(group):
            if i:
                y += V_GAP * 2
            heights.append(place(c, edge, y, side))
            y += heights[-1]
        mid = (group[0].y + group[-1].y) / 2
        for c in group:                       # centre this side on the central idea
            for d in c.walk():
                d.y -= mid
    nodes = list(root.walk())
    x0 = min(n.x for n in nodes) - MARGIN
    y0 = min(n.y - n.h / 2 for n in nodes) - MARGIN
    for n in nodes:
        n.x -= x0
        n.y -= y0
    width = max(n.x + n.w for n in nodes) + MARGIN
    height = max(n.y + n.h / 2 for n in nodes) + MARGIN
    return width, height


def connectors(root: Node):
    """(parent, child, (x1, y1), (x2, y2)) for every line of the map."""
    for p in root.walk():
        for c in p.children:
            if p.depth == 0:
                x1 = p.x + p.w / 2 + (p.w / 2 - 6) * c.side
            else:
                x1 = p.x + p.w if c.side > 0 else p.x
            x2 = c.x if c.side > 0 else c.x + c.w
            yield p, c, (x1, p.y), (x2, c.y)


# ---------- output ----------

def svg(root: Node, width: float, height: float) -> str:
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
           f'viewBox="0 0 {width:.1f} {height:.1f}" font-family="Segoe UI, Arial, sans-serif">',
           f'<title>{html.escape(root.text)}</title>',
           f'<rect width="{width:.1f}" height="{height:.1f}" fill="#ffffff"/>']
    for p, c, (x1, y1), (x2, y2) in connectors(root):
        mx = (x1 + x2) / 2
        out.append(f'<path d="M{x1:.1f},{y1:.1f} C{mx:.1f},{y1:.1f} {mx:.1f},{y2:.1f} {x2:.1f},{y2:.1f}" '
                   f'fill="none" stroke="{c.colour}" stroke-width="{3 if c.depth == 1 else 1.6}"/>')
    for n in root.walk():
        fill, ink, stroke = ("#ffffff", "#1d2433", n.colour)
        if n.depth == 0:
            fill, ink, stroke = ROOT_FILL, "#ffffff", ROOT_FILL
        elif n.depth == 1:
            fill, ink = n.colour, "#ffffff"
        out.append(f'<rect x="{n.x:.1f}" y="{n.y - n.h / 2:.1f}" width="{n.w:.1f}" height="{n.h:.1f}" '
                   f'rx="{8 if n.depth <= 1 else 6}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
        weight = ' font-weight="600"' if n.depth <= 1 else ""
        out.append(f'<text x="{n.x + n.w / 2:.1f}" y="{n.y:.1f}" font-size="{font_size(n.depth)}"{weight} '
                   f'fill="{ink}" text-anchor="middle" dominant-baseline="central">{html.escape(n.text)}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def png(root: Node, width: float, height: float, fonts: Fonts, scale: int = 2):
    from PIL import Image, ImageDraw

    def rgb(hexs: str):
        return tuple(int(hexs[i:i + 2], 16) for i in (1, 3, 5))

    s = scale
    if width * height * s * s > 60_000_000:
        fail("The map is too large to draw as a picture. Save it as SVG instead, or split it.")
    img = Image.new("RGB", (int(round(width * s)), int(round(height * s))), "white")
    d = ImageDraw.Draw(img)
    for p, c, (x1, y1), (x2, y2) in connectors(root):
        mx = (x1 + x2) / 2
        pts = []
        for k in range(25):
            t = k / 24
            a, b, cc, dd = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
            pts.append(((a * x1 + b * mx + cc * mx + dd * x2) * s, (a * y1 + b * y1 + cc * y2 + dd * y2) * s))
        d.line(pts, fill=rgb(c.colour), width=int((3 if c.depth == 1 else 1.6) * s), joint="curve")
    for n in root.walk():
        fill, ink, stroke = "#ffffff", "#1d2433", n.colour
        if n.depth == 0:
            fill, ink, stroke = ROOT_FILL, "#ffffff", ROOT_FILL
        elif n.depth == 1:
            fill, ink = n.colour, "#ffffff"
        box = [n.x * s, (n.y - n.h / 2) * s, (n.x + n.w) * s, (n.y + n.h / 2) * s]
        d.rounded_rectangle(box, radius=(8 if n.depth <= 1 else 6) * s, fill=rgb(fill), outline=rgb(stroke),
                            width=int(1.5 * s))
        f = fonts.get(font_size(n.depth) * s, n.depth <= 1)
        d.text(((n.x + n.w / 2) * s, n.y * s), n.text, fill=rgb(ink), font=f, anchor="mm")
    return img


def freemind(root: Node) -> str:
    def node(n: Node, ind: str) -> list[str]:
        pos = f' POSITION="{"right" if n.side > 0 else "left"}"' if n.depth == 1 else ""
        a = html.escape(n.text, quote=True)
        if not n.children:
            return [f'{ind}<node TEXT="{a}"{pos}/>']
        return [f'{ind}<node TEXT="{a}"{pos}>'] + [ln for c in n.children for ln in node(c, ind + " ")] + \
            [f"{ind}</node>"]

    return '<map version="1.0.1">\n' + "\n".join(node(root, "")) + "\n</map>\n"


def outline_text(root: Node) -> str:
    return "\n".join("  " * n.depth + n.text for n in root.walk()) + "\n"


def write_new(dest: Path, data: bytes) -> Path:
    dest = unique_path(dest)
    tmp = unique_path(dest.with_name(dest.name + ".part"))
    try:
        tmp.write_bytes(data)
        move_no_replace(tmp, dest)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {dest.name} appeared while saving. Run again.")
    except BaseException as e:
        remove_partial(tmp)
        if is_write_error(e):
            fail(write_error_message(dest, e))
        raise
    return dest
