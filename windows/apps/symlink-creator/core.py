"""Symlink Creator core: plan, check and make folder and file links (junctions, symbolic links, hard links).

Windows has three kinds of link:
- Junction (mklink /J): a folder that opens another folder on this computer. Any user can make one.
- Symbolic link (mklink /D for a folder, mklink for a file): like a junction but may also point to a file or
  a network share. Windows lets only administrators make them, unless Developer Mode is on.
- Hard link (mklink /H): a second name for the same file, on the same drive. Deleting one name keeps the other.
Each line of the list is a target, or "Link name | target". The links are made inside the chosen folder.
Nothing that already exists is ever replaced.
"""
from __future__ import annotations

import errno
import os
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import Callable

from smallapps_win.spec import fail

JUNCTION = "Junction (folders, no administrator rights needed)"
SYMLINK = "Symbolic link (folders or files, needs administrator or Developer Mode)"
HARDLINK = "Hard link (files on the same drive)"
TYPES = [JUNCTION, SYMLINK, HARDLINK]
MAX_LINES = 200
BAD_CHARS = set('<>:"/\\|?*') | {chr(i) for i in range(32)}
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
READY, CREATED = "ready", "created"


@dataclass
class Plan:
    line: int
    name: str
    link: Path | None
    target: Path | None
    kind: str
    status: str = READY        # 'ready', 'created', or why it was skipped / failed

    @property
    def ok(self) -> bool:
        return self.status in (READY, CREATED)


def parse_lines(text: str) -> list[tuple[int, str, str]]:
    """(line number, link name or '', target) for every non-empty line. 'Photos | D:\\Pictures' names the link."""
    out = []
    for n, raw in enumerate(str(text or "").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, target = ("", line)
        if "|" in line:  # '|' cannot be part of a Windows path, so it safely splits name from target
            name, target = (p.strip() for p in line.split("|", 1))
            if "|" in target:
                fail(f'Line {n}: use one "|" only, like  Photos | D:\\Pictures')
        out.append((n, name, target.strip().strip('"')))
    if not out:
        fail("Enter at least one folder or file to link to, one per line.")
    if len(out) > MAX_LINES:
        fail(f"Give at most {MAX_LINES} links at a time.")
    return out


def name_problem(name: str) -> str | None:
    """Why a link name cannot be used on Windows, or None."""
    if not name:
        return "no link name: write it as  Name | target"
    if len(name) > 255:
        return "the link name is longer than 255 characters"
    if any(c in BAD_CHARS for c in name):
        return 'the link name has a character Windows does not allow (< > : " / \\ | ? *)'
    if name[-1] in ". ":
        return "the link name cannot end with a dot or a space"
    if name.split(".")[0].strip().lower() in RESERVED:
        return f'"{name}" is a name Windows keeps for devices'
    return None


def is_absolute(target: str) -> bool:
    return Path(target).is_absolute() or PureWindowsPath(target).is_absolute()


def _inside(child: Path, parent: Path) -> bool:
    try:
        c = os.path.normcase(os.path.realpath(child))
        p = os.path.normcase(os.path.realpath(parent))
    except (OSError, ValueError):
        return False
    return c == p or c.startswith(p.rstrip("\\/") + os.sep)


def plan(text: str, place: Path, kind: str) -> list[Plan]:
    if kind not in TYPES:
        fail("Choose the kind of link.")
    plans: list[Plan] = []
    used: set[str] = set()
    place_dev = os.stat(place).st_dev
    for n, name, target in parse_lines(text):
        p = Plan(n, name, None, None, kind)
        plans.append(p)
        if not target:
            p.status = "no target given"
            continue
        if not is_absolute(target):
            p.status = "give the full path of the target, like D:\\Pictures"
            continue
        t = Path(target)
        p.target = t
        p.name = name or t.name
        why = name_problem(p.name)
        if why:
            p.status = why
            continue
        if not os.path.lexists(t):
            p.status = "the target was not found"
            continue
        if kind == JUNCTION:
            if not t.is_dir():
                p.status = "a junction can only point to a folder (use a hard or symbolic link for a file)"
                continue
            if str(target).startswith(("\\\\", "//")):
                p.status = "a junction cannot point to a network share (use a symbolic link)"
                continue
        if kind == HARDLINK:
            if t.is_dir():
                p.status = "a hard link can only be made for a file (use a junction for a folder)"
                continue
            try:
                if os.stat(t).st_dev != place_dev:
                    p.status = "a hard link must be on the same drive as its file"
                    continue
            except OSError:
                p.status = "the target cannot be read"
                continue
        if kind != HARDLINK and t.is_dir() and _inside(place, t):
            p.status = "the link would be inside the folder it points to, which makes an endless loop"
            continue
        link = place / p.name
        p.link = link
        key = p.name.casefold()
        if key in used:
            p.status = "another line already makes a link with this name"
            continue
        used.add(key)
        if os.path.lexists(link):
            p.status = "something with this name is already there; nothing was replaced"
            continue
    return plans


def command(p: Plan) -> str:
    """The same link as a Command Prompt line (for reference or a .bat file)."""
    if p.link is None or p.target is None:
        return ""
    flag = {JUNCTION: "/J ", HARDLINK: "/H ", SYMLINK: "/D " if p.target.is_dir() else ""}[p.kind]
    return f'mklink {flag}"{p.link}" "{p.target}"'


def friendly(e: OSError) -> str:
    win = getattr(e, "winerror", None)
    if win == 1314:  # ERROR_PRIVILEGE_NOT_HELD
        return ("Windows allows symbolic links only for administrators: run the app as administrator, "
                "turn on Developer Mode, or use a junction for a folder")
    if win == 17 or e.errno == errno.EXDEV:
        return "a hard link must be on the same drive as its file"
    if isinstance(e, FileExistsError):
        return "something with this name appeared meanwhile; nothing was replaced"
    if isinstance(e, PermissionError):
        return "no permission to make a link in this folder"
    return f"could not make the link ({e.strerror or e})"


def make(plans: list[Plan], junction: Callable[[str, str], None] | None) -> int:
    """Make every ready link. `junction(target, link)` makes a junction (Windows only; None elsewhere)."""
    made = 0
    for p in plans:
        if p.status != READY:
            continue
        try:
            if p.kind == JUNCTION:
                if junction is None:
                    p.status = "junctions can only be made on Windows"
                    continue
                junction(str(p.target), str(p.link))
            elif p.kind == SYMLINK:
                os.symlink(p.target, p.link, target_is_directory=p.target.is_dir())
            else:
                os.link(p.target, p.link)
        except OSError as e:
            p.status = friendly(e)
            continue
        if os.path.lexists(p.link):
            p.status = CREATED
            made += 1
        else:
            p.status = "Windows reported success but the link is not there"
    return made
