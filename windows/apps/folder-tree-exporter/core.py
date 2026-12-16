"""Folder Tree Exporter core: draw a folder and its contents as indented text, like Windows 'tree /f'."""
from __future__ import annotations

import os
import stat as stat_mod
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.spec import fail, human_size

STYLES = {
    "Lines (├──)": ("├── ", "└── ", "│   ", "    "),
    "Plain text (|--)": ("|-- ", "`-- ", "|   ", "    "),
    "Indent only": ("", "", "    ", "    "),
}
MAX_LINES = 200_000
MAX_LEVELS = 300  # deeper folders are not read (Python's call stack is limited)
HIDDEN = getattr(stat_mod, "FILE_ATTRIBUTE_HIDDEN", 2)


@dataclass
class Node:
    name: str
    is_dir: bool
    size: int = 0
    children: list["Node"] = field(default_factory=list)
    files: int = 0   # files anywhere below (folders only)
    dirs: int = 0    # folders anywhere below (folders only)
    note: str = ""


def _hidden(e: os.DirEntry, st) -> bool:
    return e.name.startswith(".") or bool(getattr(st, "st_file_attributes", 0) & HIDDEN)


def build(folder: Path, show_hidden: bool = False) -> tuple[Node, int]:
    """The whole tree (every level, so folder totals are right). Returns (root, unreadable count)."""
    errors = 0

    def visit(path: Path, name: str, level: int = 0) -> Node:
        nonlocal errors
        node = Node(name, True)
        if level >= MAX_LEVELS:
            node.note = f"more than {MAX_LEVELS} levels deep, not read"
            errors += 1
            return node
        try:
            entries = list(os.scandir(path))
        except OSError:
            errors += 1
            node.note = "cannot open"
            return node
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                errors += 1
                continue
            if not show_hidden and _hidden(e, st):
                continue
            if e.is_symlink() or getattr(e, "is_junction", lambda: False)():
                node.children.append(Node(e.name, False, note="link, not followed"))
                continue
            if stat_mod.S_ISDIR(st.st_mode):
                child = visit(Path(e.path), e.name, level + 1)
                node.dirs += 1 + child.dirs
                node.files += child.files
                node.size += child.size
            else:
                child = Node(e.name, False, st.st_size)
                node.files += 1
                node.size += st.st_size
            node.children.append(child)
        node.children.sort(key=lambda n: (not n.is_dir, n.name.casefold()))
        return node

    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    return visit(folder, str(folder)), errors


def render(root: Node, style: str, max_depth: int, include_files: bool, show_sizes: bool) -> list[str]:
    """Lines of text. Folders deeper than max_depth are summarised as '(N files, M folders)'."""
    if style not in STYLES:
        fail("Choose a tree style.")
    tee, last, pipe, blank = STYLES[style]

    def label(n: Node) -> str:
        text = n.name + ("\\" if n.is_dir and not n.name.endswith(("\\", "/")) else "")
        bits = []
        if show_sizes:
            bits.append(human_size(n.size))
        if n.note:
            bits.append(n.note)
        return text + (f"  [{', '.join(bits)}]" if bits else "")

    lines = [label(root)]

    def walk(n: Node, prefix: str, depth: int) -> None:
        kids = [c for c in n.children if c.is_dir or include_files]
        for i, c in enumerate(kids):
            if len(lines) >= MAX_LINES:
                return
            end = i == len(kids) - 1
            line = prefix + (last if end else tee) + label(c)
            if c.is_dir and depth == max_depth and (c.files or c.dirs):
                line += f"  ({c.files} file(s), {c.dirs} folder(s) inside, not shown)"
            lines.append(line)
            if c.is_dir and depth < max_depth:
                walk(c, prefix + (blank if end else pipe), depth + 1)

    walk(root, "", 1)
    if len(lines) >= MAX_LINES:
        lines.append(f"… stopped at {MAX_LINES:,} lines. Lower the depth or leave out files.")
    return lines
