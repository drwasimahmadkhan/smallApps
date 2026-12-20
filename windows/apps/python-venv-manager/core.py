"""Python Venv Manager core: find, inspect and create Python virtual environments.

A virtual environment ("venv") is a folder with a pyvenv.cfg file in it: the file names the Python it was made
from (home, version) and whether it can see that Python's own packages. This app finds venvs under a folder
(without following links or junctions, and without walking into a venv once found), reads each pyvenv.cfg,
checks the venv still has its python and that the Python it was made from is still installed (a venv breaks
when that Python is uninstalled or upgraded to a new folder), counts its packages from the *.dist-info folders
pip leaves in site-packages, and adds up its size.

Creating runs the chosen Python as `python -m venv <folder>` (the standard library's venv module) and never
uses a folder that already holds files. Installing from requirements.txt runs that venv's own pip and needs
the internet. Commands are run without a shell, with a time limit.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from smallapps_win.files import WalkStats, is_link_stat, need_folder, walk_files
from smallapps_win.spec import fail, human_size, number

FIND, PACKAGES, CREATE, PYTHONS = ("Find virtual environments in a folder", "Show the packages in a venv",
                                   "Create a new venv", "List the Pythons installed on this PC")
ACTIONS = [FIND, PACKAGES, CREATE, PYTHONS]
SKIP = {".git", ".hg", ".svn", "node_modules", "__pycache__", "site-packages", "$recycle.bin",
        "system volume information"}
MAX_DEPTH = 12
MAX_FOLDERS = 200_000
CREATE_TIMEOUT, INSTALL_TIMEOUT, QUICK_TIMEOUT = 300, 1800, 20
_BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


# ---------- reading a venv ----------

def parse_cfg(text: str) -> dict[str, str]:
    """pyvenv.cfg lines 'key = value' -> {key: value} (keys lower-case). Other lines are ignored."""
    out = {}
    for line in text.splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip().lower()] = v.strip()
    return out


def cfg_version(cfg: dict[str, str]) -> str:
    """'3.12.1' from 'version' (3.3-3.10, 3.11+) or 'version_info' ('3.12.1.final.0')."""
    v = cfg.get("version") or cfg.get("version_info") or ""
    m = re.match(r"(\d+)\.(\d+)(?:\.(\d+))?", v)
    return ".".join(g for g in m.groups() if g) if m else "unknown"


def venv_python(folder: Path) -> Path | None:
    for p in (folder / "Scripts" / "python.exe", folder / "bin" / "python", folder / "bin" / "python3"):
        if p.exists():
            return p
    return None


def base_python_ok(cfg: dict[str, str]) -> bool:
    """Is the Python the venv was made from still in the folder pyvenv.cfg names?"""
    home = cfg.get("home", "")
    if not home:
        return False
    h = Path(home)
    # lexists: a Microsoft Store Python is an "app execution alias" that a plain exists() cannot open
    return any(os.path.lexists(h / n) for n in ("python.exe", "python", "python3"))


def site_packages(folder: Path) -> list[Path]:
    found = [folder / "Lib" / "site-packages"]                      # Windows
    if (folder / "lib").is_dir():
        found += sorted((folder / "lib").glob("python*/site-packages"))  # macOS and Linux
    seen, out = set(), []
    for p in found:
        try:
            key = os.path.normcase(str(p.resolve()))
        except OSError:
            continue
        if p.is_dir() and key not in seen:
            seen.add(key)
            out.append(p)
    return out


def _meta(text: str) -> tuple[str, str]:
    name = version = ""
    for line in text.splitlines():
        if not line.strip():
            break                       # the headers end at the first blank line
        if line.startswith("Name:") and not name:
            name = line[5:].strip()
        elif line.startswith("Version:") and not version:
            version = line[8:].strip()
    return name, version


def packages(folder: Path) -> list[tuple[str, str]]:
    """(name, version) of every package pip installed, from *.dist-info/METADATA and *.egg-info/PKG-INFO."""
    out = {}
    for sp in site_packages(folder):
        try:
            entries = sorted(os.scandir(sp), key=lambda e: e.name.lower())
        except OSError:
            continue
        for e in entries:
            meta = None
            if e.name.endswith(".dist-info"):
                meta = Path(e.path) / "METADATA"
            elif e.name.endswith(".egg-info"):
                meta = Path(e.path) / "PKG-INFO" if e.is_dir() else Path(e.path)
            if meta is None or not meta.is_file():
                continue
            try:
                name, version = _meta(meta.read_text(encoding="utf-8", errors="replace")[:20000])
            except OSError:
                continue
            if name:
                out[name.casefold().replace("_", "-")] = (name, version or "?")
    return sorted(out.values(), key=lambda p: p[0].casefold())


def folder_size(folder: Path) -> tuple[int, int]:
    """(bytes, files) of a folder, not following links."""
    total = n = 0
    for f in walk_files(folder):
        try:
            total += f.stat(follow_symlinks=False).st_size
            n += 1
        except OSError:
            pass
    return total, n


def describe(folder: Path, with_size: bool = True) -> dict:
    cfg_file = folder / "pyvenv.cfg"
    try:
        cfg = parse_cfg(cfg_file.read_text(encoding="utf-8", errors="replace")[:20000])
        made = datetime.fromtimestamp(cfg_file.stat().st_mtime)
    except OSError:
        cfg, made = {}, None
    py = venv_python(folder)
    if py is None:
        state = "broken: no python inside"
    elif not base_python_ok(cfg):
        state = "broken: the Python it was made from is gone"
    else:
        state = "OK"
    size, files = folder_size(folder) if with_size else (0, 0)
    return {"folder": folder, "version": cfg_version(cfg), "home": cfg.get("home", ""), "state": state,
            "system": cfg.get("include-system-site-packages", "false").lower() == "true",
            "packages": len(packages(folder)), "size": size, "files": files, "made": made}


def find_venvs(root: Path, stats: WalkStats | None = None, max_depth: int = MAX_DEPTH) -> list[Path]:
    """Folders under root (root included) that hold a pyvenv.cfg. Links and junctions are never followed,
    folders such as .git and node_modules are skipped, and a venv is not searched inside."""
    stats = stats if stats is not None else WalkStats()
    found, stack, visited = [], [(Path(root), 0)], 0
    while stack:
        d, depth = stack.pop()
        visited += 1
        if visited > MAX_FOLDERS:
            stats.skipped += 1
            break
        if (d / "pyvenv.cfg").is_file():
            found.append(d)
            continue
        if depth >= max_depth:
            continue
        try:
            with os.scandir(d) as it:
                entries = sorted(it, key=lambda e: e.name.lower())
        except OSError:
            stats.unreadable += 1
            continue
        subs = []
        for e in entries:
            try:
                if e.is_symlink() or is_link_stat(e.stat(follow_symlinks=False)):
                    if e.is_dir():
                        stats.links += 1
                    continue
                if e.is_dir(follow_symlinks=False):
                    if e.name.lower() in SKIP:
                        stats.skipped += 1
                    else:
                        subs.append((Path(e.path), depth + 1))
            except OSError:
                stats.unreadable += 1
        stack.extend(reversed(subs))
    return found


# ---------- the Pythons on this PC ----------

_PY_LINE = re.compile(r"^\s*-(?:V:)?(\S+)\s+(\*)?\s*(.+?)\s*$")


def parse_py_list(text: str) -> list[dict]:
    """Lines of `py -0p` (the Python launcher for Windows), old and new styles:
         -V:3.12 *        C:\\...\\Python312\\python.exe      (new)
         -3.9-64 *        C:\\Python39\\python.exe            (old)"""
    out = []
    for line in text.splitlines():
        m = _PY_LINE.match(line)
        if m and re.search(r"python[0-9.]*(w)?(\.exe)?$", m.group(3), re.IGNORECASE):
            out.append({"tag": m.group(1), "default": bool(m.group(2)), "path": m.group(3)})
    return out


def parse_version(text: str) -> tuple[int, int, int] | None:
    """'Python 3.12.1' -> (3, 12, 1)."""
    m = re.search(r"Python\s+(\d+)\.(\d+)(?:\.(\d+))?", text or "")
    return (int(m[1]), int(m[2]), int(m[3] or 0)) if m else None


def run_cmd(cmd: list[str], timeout: int, cwd: Path | None = None) -> tuple[int, str]:
    """Run a program (no shell, no console window), return (exit code, output). Never raises."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, cwd=cwd, creationflags=flags,
                           stdin=subprocess.DEVNULL)
    except FileNotFoundError:
        return 127, f"{cmd[0]} was not found."
    except subprocess.TimeoutExpired:
        return 124, f"It took longer than {timeout // 60 or 1} minute(s) and was stopped."
    except OSError as e:
        return 126, f"{cmd[0]} could not be run ({e.strerror or e})."
    out = (p.stdout or b"") + (p.stderr or b"")
    for enc in ("utf-8", "cp1252"):
        try:
            return p.returncode, out.decode(enc)
        except UnicodeDecodeError:
            continue
    return p.returncode, out.decode("latin-1")


def installed_pythons() -> list[dict]:
    """The Pythons the py launcher knows (Windows), else python3/python on PATH."""
    found = []
    if os.name == "nt":
        code, out = run_cmd(["py", "-0p"], QUICK_TIMEOUT)
        if code == 0:
            found = parse_py_list(out)
    if not found:
        for name in ("python3", "python"):
            w = shutil.which(name)
            if w and all(os.path.normcase(w) != os.path.normcase(f["path"]) for f in found):
                found.append({"tag": name, "default": not found, "path": w})
    return found


def tail(text: str, lines: int = 12) -> str:
    return "\n".join(text.strip().splitlines()[-lines:])


def choose_python(value) -> tuple[str, tuple[int, int, int]]:
    """The Python to make the venv with (path) and its version; checked by running it."""
    t = str(value or "").strip().strip('"')
    if not t:
        if getattr(sys, "frozen", False):        # the packaged .exe is not a Python
            pys = installed_pythons()
            if not pys:
                fail("No Python was found on this PC. Install Python from python.org (tick \"Add python.exe to "
                     "PATH\") or choose python.exe in \"Python to use\".")
            t = next((p["path"] for p in pys if p["default"]), pys[0]["path"])
        else:
            t = sys.executable
    p = Path(t)
    if p.is_dir():
        fail(f"{p} is a folder. Choose the python.exe inside it.")
    if not p.is_file() and not shutil.which(t):
        fail(f"Python not found: {t}")
    if not re.fullmatch(r"python(\d+(\.\d+)?)?(\.exe)?", p.name, re.IGNORECASE):
        fail(f"{p.name} is not a Python program. Choose python.exe (the app runs it to make the venv).")
    code, out = run_cmd([t, "--version"], QUICK_TIMEOUT)
    ver = parse_version(out)
    if code != 0 or ver is None:
        fail(f"{t} did not answer like a Python program. Choose python.exe.")
    if ver < (3, 3):
        fail(f"{t} is Python {ver[0]}.{ver[1]}; virtual environments need Python 3.3 or newer.")
    return t, ver


def venv_name(value) -> str:
    n = " ".join(str(value or "").split())
    if not n:
        fail("Type a name for the venv folder, such as .venv.")
    if _BAD_NAME.search(n) or n in (".", ".."):
        fail(f"\"{n}\" cannot be a folder name. Leave out < > : \" / \\ | ? *.")
    if n.split(".")[0].lower() in _RESERVED or n.endswith((".", " ")):
        fail(f"Windows does not allow a folder called \"{n}\". Choose another name.")
    if len(n) > 100:
        fail("The venv name is too long (at most 100 characters).")
    return n


def create_command(python: str, target: Path, system_site: bool = False, without_pip: bool = False,
                   upgrade_deps: bool = False, version: tuple[int, int, int] = (3, 12, 0)) -> list[str]:
    if without_pip and upgrade_deps:
        fail("Updating pip needs pip: untick \"Without pip\" or the update.")
    cmd = [python, "-m", "venv"]
    if system_site:
        cmd.append("--system-site-packages")
    if without_pip:
        cmd.append("--without-pip")
    elif upgrade_deps:
        if version < (3, 9):
            fail("Updating pip while creating needs Python 3.9 or newer. Untick it.")
        cmd.append("--upgrade-deps")
    return cmd + [str(target)]


def check_target(parent_value, name_value) -> Path:
    parent = need_folder(parent_value, "folder to make the venv in")
    target = parent / venv_name(name_value)
    if target.exists():
        if not target.is_dir():
            fail(f"{target} is a file. Choose another name.")
        try:
            if any(os.scandir(target)):
                fail(f"{target} already exists and has files in it. Choose another name; nothing was changed.")
        except OSError as e:
            fail(f"{target} cannot be read ({e.strerror or e}).")
    return target


def activate_lines(target: Path) -> list[tuple[str, str]]:
    if os.name == "nt" or (target / "Scripts").is_dir():
        return [("Activate in Command Prompt", f'"{target}\\Scripts\\activate.bat"'),
                ("Activate in PowerShell", f'& "{target}\\Scripts\\Activate.ps1"')]
    return [("Activate in a terminal", f'source "{target}/bin/activate"'),
            ("Activate in PowerShell", f'& "{target}/bin/Activate.ps1"')]


def requirements(value, target_parent: Path) -> Path | None:
    t = str(value or "").strip().strip('"')
    if not t:
        return None
    p = Path(t)
    if not p.is_absolute():
        p = target_parent / p
    if not p.is_file():
        fail(f"Requirements file not found: {p}")
    return p


def when(d: datetime | None) -> str:
    return d.strftime("%Y-%m-%d") if d else "?"


def count(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def size_text(n: int) -> str:
    return human_size(n)


def max_depth_value(value) -> int:
    return int(number(value, "How deep to look (folders)", minimum=1, maximum=MAX_DEPTH, integer=True))
