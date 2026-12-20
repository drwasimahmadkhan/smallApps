"""Dependency Graph Viewer core: which module of a Python project imports which.

Every .py file under the project folder is parsed with Python's own parser (ast), never run. Each import is
resolved the way Python would find it: absolute names against the project's own modules (a "src" folder without
__init__.py is treated as the src layout), relative imports (from . import x) against the file's package,
a plain `import helpers` next to a script against that script's folder, and a package that sits in a folder the
project puts on sys.path (lib/, shared/...) when only one folder has a package of that name. What is not in the project is standard
library (sys.stdlib_module_names) or third-party.

Import cycles are found with Tarjan's strongly connected components over module-level imports only: imports
inside a function run later and imports under `if TYPE_CHECKING:` never run, so neither can make a module fail
to import. Folders such as .git, venvs, node_modules, build and dist are skipped, and links and junctions are
never followed.
"""
from __future__ import annotations

import ast
import re
import sys
import time
import warnings
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.files import WalkStats, need_folder, output_file, walk_files, write_error_message
from smallapps_win.spec import fail

TABLE, CYCLES, THIRD, FOCUS, GRAPH = ("Modules and their imports", "Import cycles", "Third-party packages used",
                                      "What one module needs and what needs it", "Graph as text")
VIEWS = [TABLE, CYCLES, THIRD, FOCUS, GRAPH]
DOT, MERMAID = "Graphviz DOT", "Mermaid"
SKIP_NAMES = [".git", ".hg", ".svn", "__pycache__", ".venv", "venv", "env", ".env", "node_modules", "build", "dist",
              "site-packages", ".tox", ".nox", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".eggs", ".idea",
              ".vscode", re.compile(r".*\.egg-info", re.IGNORECASE)]
MAX_FILES = 20_000
MAX_FILE_BYTES = 5 * 1024 * 1024
STDLIB = set(getattr(sys, "stdlib_module_names", ())) | {"__future__"}
# Import name -> name to pip install, for well-known packages where the two differ.
PIP_NAMES = {"PIL": "Pillow", "cv2": "opencv-python", "yaml": "PyYAML", "sklearn": "scikit-learn",
             "skimage": "scikit-image", "bs4": "beautifulsoup4", "dateutil": "python-dateutil",
             "dotenv": "python-dotenv", "docx": "python-docx", "pptx": "python-pptx", "Crypto": "pycryptodome",
             "serial": "pyserial", "win32api": "pywin32", "win32con": "pywin32", "win32com": "pywin32",
             "pywintypes": "pywin32", "jwt": "PyJWT", "fitz": "PyMuPDF", "OpenSSL": "pyOpenSSL", "usb": "pyusb",
             "gi": "PyGObject", "attr": "attrs", "magic": "python-magic", "Levenshtein": "python-Levenshtein"}


@dataclass
class Imp:
    name: str            # the module as written, made absolute for relative imports ("" if it could not be)
    names: list[str]     # for `from x import a, b`: a, b
    line: int
    lazy: bool           # inside a function
    typing_only: bool    # under `if TYPE_CHECKING:`
    relative: bool = False
    written: str = ""


@dataclass
class Module:
    name: str
    path: Path
    is_package: bool
    lines: int = 0
    error: str = ""
    imports: list[Imp] = field(default_factory=list)


# ---------- reading the files ----------

def module_name(rel: Path, src_layout: bool, prefix: str = "") -> tuple[str, bool]:
    """'shop/billing.py' -> ('shop.billing', False); 'shop/__init__.py' -> ('shop', True). `prefix` is the
    project folder's own name when that folder is itself a package (has __init__.py)."""
    parts = ([prefix] if prefix else []) + list(rel.with_suffix("").parts)
    if src_layout and parts and parts[0] == "src":
        parts = parts[1:]
    is_pkg = parts[-1] == "__init__"
    if is_pkg:
        parts = parts[:-1]
    return ".".join(parts) or "__init__", is_pkg


def _is_type_checking(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or \
        (isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING")


def imports_of(tree: ast.AST) -> list[tuple]:
    """(module, names, level, line, lazy, typing_only) for every import statement in a parsed file."""
    out = []

    def visit(node, lazy, typing_only):
        if isinstance(node, ast.Import):
            for a in node.names:
                out.append((a.name, [], 0, node.lineno, lazy, typing_only))
            return
        if isinstance(node, ast.ImportFrom):
            out.append((node.module or "", [a.name for a in node.names], node.level, node.lineno, lazy, typing_only))
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            lazy = True
        if isinstance(node, ast.If) and _is_type_checking(node.test):
            for child in node.body:
                visit(child, lazy, True)
            for child in node.orelse:
                visit(child, lazy, typing_only)
            return
        for child in ast.iter_child_nodes(node):
            visit(child, lazy, typing_only)

    visit(tree, False, False)
    return out


def absolute(mod: Module, written: str, level: int) -> str:
    """The absolute name of a relative import, or '' if it climbs above the project."""
    if level == 0:
        return written
    pkg = mod.name.split(".") if mod.is_package else mod.name.split(".")[:-1]
    if level - 1 >= len(pkg):          # Python: "attempted relative import beyond top-level package"
        return ""
    base = pkg[:len(pkg) - (level - 1)]
    return ".".join(base + ([written] if written else []))


def scan(root: Path) -> tuple[dict[str, Module], WalkStats, int]:
    """Every module of the project (by dotted name), parsed. Returns (modules, walk stats, files skipped)."""
    stats = WalkStats()
    src_layout = (root / "src").is_dir() and not (root / "src" / "__init__.py").exists()
    prefix = root.resolve().name if (root / "__init__.py").is_file() and root.resolve().name.isidentifier() else ""
    modules: dict[str, Module] = {}
    skipped = 0
    for f in walk_files(root, skip_names=SKIP_NAMES, stats=stats):
        if f.suffix.lower() not in (".py", ".pyw"):
            continue
        if len(modules) >= MAX_FILES:
            fail(f"The folder has more than {MAX_FILES:,} Python files. Choose the project folder itself, "
                 "not a whole drive.")
        rel = f.relative_to(root)
        name, is_pkg = module_name(rel, src_layout, prefix)
        m = Module(name, f, is_pkg)
        try:
            if f.stat().st_size > MAX_FILE_BYTES:
                m.error = "larger than 5 MB, not read"
                raw = None
            else:
                raw = f.read_bytes()
        except OSError as e:
            m.error, raw = f"could not be read ({e.strerror or e})", None
        if raw is not None:
            m.lines = raw.count(b"\n") + (1 if raw and not raw.endswith(b"\n") else 0)
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")          # SyntaxWarning for odd escapes in old code
                    tree = ast.parse(raw, filename=str(f))   # bytes: honours a BOM and "# coding:" lines
            except (SyntaxError, ValueError, UnicodeDecodeError, MemoryError, RecursionError) as e:
                line = getattr(e, "lineno", None)
                m.error = f"cannot be parsed{f' (line {line})' if line else ''}: {getattr(e, 'msg', None) or e}"
            else:
                for written, names, level, line, lazy, typing_only in imports_of(tree):
                    m.imports.append(Imp(absolute(m, written, level), names, line, lazy, typing_only, level > 0,
                                         "." * level + written))
        if name in modules:      # a.py next to a/ package: Python picks the package
            skipped += 1
            if not is_pkg:
                continue
        modules[name] = m
    return modules, stats, skipped


# ---------- the graph ----------

@dataclass
class Graph:
    modules: dict[str, Module]
    edges: dict[str, dict[str, str]]            # module -> {imported internal module: "top" / "lazy" / "typing"}
    external: dict[str, dict[str, set[str]]]    # "stdlib"/"third" -> {top-level name: {modules using it}}
    problems: list[list] = field(default_factory=list)


def _longest_internal(name: str, modules: dict) -> str | None:
    parts = name.split(".")
    for i in range(len(parts), 0, -1):
        cand = ".".join(parts[:i])
        if cand in modules:
            return cand
    return None


def nested_tops(modules: dict) -> dict[str, set[str]]:
    """{name: the folders (as dotted prefixes) that hold a module or package of that name below the top}."""
    out: dict[str, set[str]] = defaultdict(set)
    for m in modules:
        parts = m.split(".")
        for i in range(1, len(parts)):
            out[parts[i]].add(".".join(parts[:i]))
    return out


def resolve(mod: Module, imp: Imp, modules: dict, tops: dict | None = None) -> list[str]:
    """Internal modules this import loads (the deepest that exists). [] if it is not part of the project."""
    if not imp.name:
        return []
    bases = []
    first = imp.name.split(".")[0]
    folder = mod.name.rsplit(".", 1)[0] if "." in mod.name and not mod.is_package else ""
    if not imp.relative and folder and folder not in modules:
        # a script in a plain folder (no __init__.py): Python looks in the script's own folder first
        if f"{folder}.{first}" in modules:
            bases.append(f"{folder}.{imp.name}")
    bases.append(imp.name)
    if not imp.relative and first not in modules and first not in STDLIB and tops and len(tops.get(first, ())) == 1:
        # a package inside a folder the project puts on sys.path (such as lib/ or shared/)
        bases.append(f"{next(iter(tops[first]))}.{imp.name}")
    for base in bases:
        hit = _longest_internal(base, modules)
        if hit is None or (base != imp.name and not hit.endswith("." + first) and f".{first}." not in hit + "."):
            continue                      # only the folder matched, not the module
        wanted = [n for n in imp.names if n != "*"]
        subs = [f"{base}.{n}" for n in wanted if f"{base}.{n}" in modules]
        targets = subs + ([] if subs and len(subs) == len(wanted) else [hit])
        return [t for t in dict.fromkeys(targets) if t != mod.name]
    return []


def build(modules: dict[str, Module]) -> Graph:
    edges: dict[str, dict[str, str]] = {m: {} for m in modules}
    external = {"stdlib": defaultdict(set), "third": defaultdict(set)}
    internal_tops = {n.split(".")[0] for n in modules}
    problems = []
    rank = {"top": 0, "lazy": 1, "typing": 2}
    tops = nested_tops(modules)
    for name, mod in modules.items():
        if mod.error:
            problems.append([name, str(mod.path), mod.error])
        for imp in mod.imports:
            if imp.relative and not imp.name:
                problems.append([name, f"line {imp.line}", f"from {imp.written} import ... goes above the project folder"])
                continue
            kind = "typing" if imp.typing_only else "lazy" if imp.lazy else "top"
            targets = resolve(mod, imp, modules, tops)
            if targets:
                for t in targets:
                    old = edges[name].get(t)
                    if old is None or rank[kind] < rank[old]:
                        edges[name][t] = kind
                continue
            if imp.relative:
                problems.append([name, f"line {imp.line}", f"from {imp.written} import ...: no such module in the project"])
                continue
            top = imp.name.split(".")[0]
            if top in internal_tops:
                problems.append([name, f"line {imp.line}", f"import {imp.name}: no such module in the project"])
            elif top in STDLIB:
                external["stdlib"][top].add(name)
            else:
                external["third"][top].add(name)
    return Graph(modules, edges, external, problems)


def cycles(g: Graph) -> list[list[str]]:
    """One import loop per group of modules that import each other at module level (Tarjan's SCC)."""
    adj = {m: sorted(t for t, k in g.edges[m].items() if k == "top") for m in g.modules}
    index, low, on, stack, comps = {}, {}, set(), [], []
    counter = [0]

    def strong(v):
        work = [(v, iter(adj[v]))]
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        while work:
            node, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter[0]
                    counter[0] += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(adj[w])))
                    break
                if w in on:
                    low[node] = min(low[node], index[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[node])
                if low[node] == index[node]:
                    comp = []
                    while True:
                        w = stack.pop()
                        on.discard(w)
                        comp.append(w)
                        if w == node:
                            break
                    comps.append(comp)

    for v in sorted(adj):
        if v not in index:
            strong(v)
    loops = []
    for comp in comps:
        members = set(comp)
        if len(comp) == 1 and comp[0] not in adj[comp[0]]:
            continue
        start = min(comp)
        loops.append(_loop(start, members, adj))
    return sorted(loops, key=lambda c: (len(c), c))


def _loop(start: str, members: set[str], adj: dict) -> list[str]:
    """A shortest path start -> ... -> start inside one strongly connected group (breadth first)."""
    prev = {start: None}
    queue = [start]
    while queue:
        nxt = []
        for v in queue:
            for w in adj[v]:
                if w not in members:
                    continue
                if w == start:
                    path = [v]
                    while prev[path[-1]] is not None:
                        path.append(prev[path[-1]])
                    return list(reversed(path)) + [start]
                if w not in prev:
                    prev[w] = v
                    nxt.append(w)
        queue = nxt
    return [start, start]


def reach(g: Graph, start: str, reverse: bool = False) -> dict[str, int]:
    """Modules reachable from start (what it needs, or with reverse=True what needs it), with the distance."""
    adj: dict[str, set[str]] = defaultdict(set)
    for a, ts in g.edges.items():
        for b in ts:
            (adj[b] if reverse else adj[a]).add(a if reverse else b)
    dist, queue = {start: 0}, [start]
    while queue:
        nxt = []
        for v in queue:
            for w in sorted(adj[v]):
                if w not in dist:
                    dist[w] = dist[v] + 1
                    nxt.append(w)
        queue = nxt
    dist.pop(start)
    return dist


def find_module(g: Graph, value) -> str:
    import difflib

    t = str(value or "").strip()
    if not t:
        fail("Type the module to look at, such as shop.billing (see the modules table).")
    if t in g.modules:
        return t
    t2 = t.replace("\\", "/").removesuffix(".py").replace("/", ".")
    hits = [m for m in g.modules if m == t2 or m.endswith("." + t2)]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        fail(f"\"{t}\" matches {len(hits)} modules: {', '.join(sorted(hits)[:6])}. Type the full name.")
    close = difflib.get_close_matches(t2, list(g.modules), n=3, cutoff=0.6)
    fail(f"There is no module \"{t}\" in this project." + (f" Did you mean {', '.join(close)}?" if close else ""))


def _id(name: str) -> str:
    return "m_" + re.sub(r"\W", "_", name)


def graph_text(g: Graph, fmt: str, with_external: bool = False) -> str:
    lines = []
    if fmt == DOT:
        lines.append("digraph imports {\n  rankdir=LR;\n  node [shape=box, fontname=\"Segoe UI\"];")
        for m in sorted(g.modules):
            lines.append(f'  "{m}";')
        for a in sorted(g.edges):
            for b, kind in sorted(g.edges[a].items()):
                style = "" if kind == "top" else " [style=dashed]"
                lines.append(f'  "{a}" -> "{b}"{style};')
        if with_external:
            for top, users in sorted(g.external["third"].items()):
                lines.append(f'  "{top}" [shape=ellipse, color=gray40];')
                lines += [f'  "{u}" -> "{top}" [color=gray60];' for u in sorted(users)]
        lines.append("}")
    else:
        lines.append("graph LR")
        for m in sorted(g.modules):
            lines.append(f'  {_id(m)}["{m}"]')
        for a in sorted(g.edges):
            for b, kind in sorted(g.edges[a].items()):
                lines.append(f"  {_id(a)} {'-->' if kind == 'top' else '-.->'} {_id(b)}")
        if with_external:
            for top, users in sorted(g.external["third"].items()):
                lines.append(f'  {_id("ext." + top)}(["{top}"])')
                lines += [f"  {_id(u)} --> {_id('ext.' + top)}" for u in sorted(users)]
    return "\n".join(lines) + "\n"


def save_text(text: str, target: str, fmt: str, root: Path) -> Path:
    suffix = ".dot" if fmt == DOT else ".mmd"
    out = output_file(target, root / f"imports {time.strftime('%Y-%m-%d')}{suffix}", suffix,
                      allowed=(".gv", ".txt", ".md"))
    try:
        with open(out, "x", encoding="utf-8", newline="\n") as f:
            f.write(text)
    except FileExistsError:
        fail(f"{out.name} was created by another program just now. Try again.")
    except OSError as e:
        fail(write_error_message(out, e))
    return out


def project(value) -> tuple[Path, Graph, WalkStats, int]:
    root = need_folder(value, "project folder")
    modules, stats, skipped = scan(root)
    if not modules:
        fail(f"There are no .py files in {root} (folders such as .venv, build and node_modules are skipped).")
    return root, build(modules), stats, skipped
