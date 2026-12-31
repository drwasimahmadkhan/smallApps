"""Category suites: one window that lists many Windows apps and opens each one exactly as its own .exe would.

A suite is a folder windows/suites/<suite>/ with
  - suite.txt: "name: <title>", then "[Group]" lines and one app folder name (windows/apps/<slug>) per line;
  - app.py: calls smallapps_win.suite_gui.main("<suite>");
  - requirements.txt: the union of the members' requirements.txt (written by tools/suite_build.py).

Every member is loaded with loader.load(), which gives each app's app.py and core.py module names of their own
(smallapp_<slug>_app, smallapp_<slug>_core), so two members that both have a core.py never share or replace each
other's module. Nothing here imports tkinter, so the suite logic is testable without a screen.
"""
from __future__ import annotations

import ast
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from . import loader

# Members whose own `if __name__ == "__main__":` does more than show the window. The suite does the same:
#   REAL_FLAG: the app sets the module global REAL = True before run(SPEC) (it then registers global hotkeys);
#   RUN_FLAG:  the app is started again by Task Scheduler with "--run ..." and works without a window.
REAL_FLAG = ("hotkey-launcher", "quick-notes-hotkey", "volume-mixer-shortcuts")
RUN_FLAG = ("backup-scheduler",)


def windows_root() -> Path:
    """The folder that holds apps/ and suites/: windows/ from source, the unpacked bundle in a built .exe."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[2]


@dataclass
class Suite:
    slug: str
    name: str
    groups: list[tuple[str, list[str]]] = field(default_factory=list)

    @property
    def members(self) -> list[str]:
        return [m for _g, ms in self.groups for m in ms]


def parse_suite(text: str, slug: str = "") -> Suite:
    """Read suite.txt. Raises ValueError (with the line number) on a missing name, an app before any group or
    an app listed twice."""
    suite = Suite(slug, "")
    seen: set[str] = set()
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("name:"):
            suite.name = line[5:].strip()
        elif line.startswith("[") and line.endswith("]"):
            suite.groups.append((line[1:-1].strip(), []))
        else:
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", line):
                raise ValueError(f"suite.txt line {n}: {line!r} is not an app folder name")
            if not suite.groups:
                raise ValueError(f"suite.txt line {n}: {line} comes before any [Group] line")
            if line in seen:
                raise ValueError(f"suite.txt line {n}: {line} is listed twice")
            seen.add(line)
            suite.groups[-1][1].append(line)
    if not suite.name:
        raise ValueError("suite.txt has no 'name:' line")
    return suite


def suite_dirs(root: Path | None = None) -> list[Path]:
    base = (root or windows_root()) / "suites"
    return sorted(p for p in base.iterdir() if (p / "suite.txt").is_file()) if base.is_dir() else []


def read_suite(slug: str, root: Path | None = None) -> Suite:
    path = (root or windows_root()) / "suites" / slug / "suite.txt"
    return parse_suite(path.read_text(encoding="utf-8"), slug)


@dataclass
class Member:
    slug: str
    group: str
    name: str = ""
    tagline: str = ""
    module: object = None      # the app's app.py module (its SPEC is module.SPEC)
    error: str = ""            # why it could not be loaded (shown in the list instead of crashing the suite)

    @property
    def spec(self) -> dict | None:
        return getattr(self.module, "SPEC", None) if self.module is not None else None


def load_member(slug: str, group: str = "", root: Path | None = None) -> Member:
    """Load windows/apps/<slug>/app.py (and its own core.py) under names of its own; never raises."""
    m = Member(slug, group, name=slug)
    try:
        m.module = loader.load((root or windows_root()) / "apps" / slug / "app.py")
        spec = m.module.SPEC
        m.name, m.tagline = spec["name"], spec["tagline"]
    except Exception as e:  # noqa: BLE001 - one broken app must not stop the others opening
        m.module, m.error = None, f"{type(e).__name__}: {e}"
    return m


def load_members(suite: Suite, root: Path | None = None) -> list[Member]:
    return [load_member(s, g, root) for g, ms in suite.groups for s in ms]


def _words(text: str) -> list[str]:
    return re.findall(r"[0-9a-z]+", text.lower())


def matches(query: str, member: Member) -> bool:
    """True when every word of the query starts a word of the app's name, tagline, group or folder name
    ("pdf pass" finds PDF Password Protect; an empty query shows everything)."""
    have = set(_words(" ".join((member.name, member.tagline, member.group, member.slug))))
    return all(any(h.startswith(q) for h in have) for q in _words(query))


def search(query: str, members: list[Member]) -> list[Member]:
    """The members that match, in suite order, the ones whose NAME matches every word first."""
    hits = [m for m in members if matches(query, m)]
    words = _words(query)

    def in_name(m: Member) -> bool:
        have = _words(m.name)
        return all(any(h.startswith(q) for h in have) for q in words)

    return sorted(hits, key=lambda m: not in_name(m)) if words else hits


def prepare(member: Member) -> dict:
    """Do what the member's own `if __name__ == "__main__":` does before it shows its window; returns SPEC."""
    if member.module is None:
        raise RuntimeError(f"{member.slug} could not be loaded: {member.error}")
    if member.slug in REAL_FLAG:
        member.module.REAL = True
    return member.module.SPEC


def run_flag_member(suite: Suite, argv: list[str]) -> str | None:
    """The member a "--run" command line is for (Task Scheduler starts the suite's .exe with the member's own
    arguments), or None for a normal start."""
    if "--run" not in argv:
        return None
    found = [s for s in suite.members if s in RUN_FLAG]
    return found[0] if found else None


# ---------- building one .exe for a suite (used by tools/suite_build.py) ----------

def read_requirements(path: Path) -> list[str]:
    if not path.is_file():
        return []
    return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")]


def requirements_union(slugs: list[str], root: Path | None = None) -> list[str]:
    """Every member's requirements.txt line once, sorted by package name. Two members that pin the same package
    to different versions raise ValueError (the .exe can hold only one)."""
    pins: dict[str, str] = {}
    for s in slugs:
        for line in read_requirements((root or windows_root()) / "apps" / s / "requirements.txt"):
            key = re.split(r"[<>=!~;\[ ]", line, maxsplit=1)[0].strip().lower().replace("_", "-")
            if key in pins and pins[key] != line:
                raise ValueError(f"{s} needs {line} but another member needs {pins[key]}")
            pins[key] = line
    return [pins[k] for k in sorted(pins)]


def requirements_text(suite: Suite, root: Path | None = None) -> str:
    lines = requirements_union(suite.members, root)
    head = (f"# {suite.name} suite: every package its apps need (union of their requirements.txt).\n"
            "# Written by: python windows/tools/suite_build.py --write-requirements\n")
    return head + "".join(f"{ln}\n" for ln in lines)


def build_extra_union(slugs: list[str], root: Path | None = None) -> list[str]:
    """The members' build_extra.txt PyInstaller options (first line, as build.bat reads it), each option with
    its value once, in member order."""
    out: list[list[str]] = []
    for s in slugs:
        p = (root or windows_root()) / "apps" / s / "build_extra.txt"
        if not p.is_file():
            continue
        lines = p.read_text(encoding="utf-8").splitlines()
        tokens = lines[0].split() if lines else []
        groups: list[list[str]] = []
        for t in tokens:
            if t.startswith("-") or not groups:
                groups.append([t])
            else:
                groups[-1].append(t)
        for g in groups:
            if g not in out:
                out.append(g)
    return [t for g in out for t in g]


def bundled_files(slug: str, root: Path | None = None) -> list[Path]:
    """The files of an app folder that the suite's .exe carries: its code and data, not tests or docs."""
    d = (root or windows_root()) / "apps" / slug
    skip = {"README.md", "requirements.txt", "build_extra.txt"}
    return sorted(p for p in d.iterdir() if p.is_file() and p.name not in skip and not p.name.startswith("test_")
                  and p.suffix not in (".pyc",))


def imported_modules(path: Path) -> set[str]:
    """Every module an app file imports, at the top or inside a function ("PIL.Image", "smallapps_win.live").
    The suite loads members from files, so PyInstaller cannot see these imports by itself."""
    tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            mods.add(node.module)
            mods.update(f"{node.module}.{a.name}" for a in node.names if a.name != "*")
    return mods


def hidden_imports(slugs: list[str], root: Path | None = None, exists=None) -> list[str]:
    """Modules to pass to PyInstaller as --hidden-import for these members: everything they import except their
    own sibling files (core) and __future__. `exists(name)` filters "from x import name" pairs that are not
    modules (default: importlib's find_spec on the building computer)."""
    if exists is None:
        import importlib.util

        def exists(name: str) -> bool:
            try:
                return importlib.util.find_spec(name) is not None
            except (ImportError, ValueError, AttributeError):
                return False
    found: set[str] = set()
    for s in slugs:
        files = bundled_files(s, root)
        local = {p.stem for p in files if p.suffix == ".py"}
        for p in files:
            if p.suffix != ".py":
                continue
            for mod in imported_modules(p):
                top = mod.split(".")[0]
                if top in local or top == "__future__":
                    continue
                found.add(mod)
    keep = set()
    for mod in found:
        if "." not in mod or exists(mod):
            keep.add(mod)
    return sorted(keep)


def exe_name(suite: Suite) -> str:
    """'Files & Folders' -> 'FilesFoldersSuite' (file-system friendly, like tools/exe_name.py for apps)."""
    return re.sub(r"[^A-Za-z0-9]+", "", suite.name.title()) + "Suite"
