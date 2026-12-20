"""Build Artifact Cleaner core: find build output and cache folders that tools can make again, and delete them.

Generic names (build, dist, bin, obj, target, .gradle) only count next to the project file that makes them, so a
folder called 'build' that holds your own documents is never touched."""
from __future__ import annotations

import fnmatch
import os
import re
import stat as stat_mod
from pathlib import Path

from smallapps_win.files import is_link_stat
from smallapps_win.spec import fail

ALWAYS = None
PY_PROJECT = ("setup.py", "pyproject.toml", "setup.cfg")
# (folder name or pattern, files that must sit next to it (None = the name alone is enough), kind)
RULES = [
    ("__pycache__", ALWAYS, "Python"), (".pytest_cache", ALWAYS, "Python"), (".mypy_cache", ALWAYS, "Python"),
    (".ruff_cache", ALWAYS, "Python"), (".tox", ALWAYS, "Python"), (".nox", ALWAYS, "Python"),
    (".hypothesis", ALWAYS, "Python"), ("htmlcov", ALWAYS, "Python"), ("*.egg-info", ALWAYS, "Python"),
    ("build", PY_PROJECT, "Python"), ("dist", PY_PROJECT, "Python"),
    (".next", ALWAYS, "JavaScript"), (".nuxt", ALWAYS, "JavaScript"), (".svelte-kit", ALWAYS, "JavaScript"),
    (".parcel-cache", ALWAYS, "JavaScript"), (".turbo", ALWAYS, "JavaScript"), (".angular", ALWAYS, "JavaScript"),
    ("dist", ("package.json",), "JavaScript"),  # not 'build': old Vue/webpack templates keep config source there
    ("bin", ("*.csproj", "*.vbproj", "*.fsproj"), ".NET"), ("obj", ("*.csproj", "*.vbproj", "*.fsproj"), ".NET"),
    ("target", ("pom.xml",), "Java/Kotlin"),
    ("build", ("build.gradle", "build.gradle.kts"), "Java/Kotlin"),
    (".gradle", ("build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts", "gradlew"), "Java/Kotlin"),
    ("target", ("Cargo.toml",), "Rust"),
    ("CMakeFiles", ALWAYS, "C/C++"), ("build", ("CMakeLists.txt",), "C/C++"),
    (".dart_tool", ALWAYS, "Flutter/Dart"), ("build", ("pubspec.yaml",), "Flutter/Dart"),
]
KINDS = ["All kinds", "Python", "JavaScript", ".NET", "Java/Kotlin", "Rust", "C/C++", "Flutter/Dart"]
NEVER_ENTER = {".git", ".svn", ".hg", "node_modules"}  # not ours to clean here (Node Modules Cleaner does that)
PROTECTED = {".git", ".svn", ".hg", "src", "source", "docs", "documents", "desktop", "downloads", "pictures",
             "windows", "program files", "program files (x86)", "users", "appdata"}


def parse_extra(text: str) -> list[str]:
    """Extra folder names the user wants removed wherever they appear (no paths, no wildcards)."""
    out = []
    for part in re.split(r"[,;\n]+", text or ""):
        name = part.strip()
        if not name:
            continue
        if any(c in name for c in '\\/:*?"<>|') or name in (".", ".."):
            fail(f'"{name}" is not a folder name. Give plain names like .cache or out, without paths or wildcards.')
        if name.lower() in PROTECTED:
            fail(f'"{name}" is too risky to delete everywhere it appears. Remove it from the extra names.')
        out.append(name)
    return out


PROJECT_FILES = ("package.json", "setup.py", "pyproject.toml", "cargo.toml", "pom.xml", "build.gradle",
                 "build.gradle.kts", "cmakelists.txt", "pubspec.yaml", "*.csproj", "*.vbproj", "*.fsproj", "*.sln")


def looks_like_source(path: str) -> str | None:
    """A 'build' or 'bin' folder that itself holds a project file or a .git folder is someone's source, not output."""
    try:
        names = [n.lower() for n in os.listdir(long_path(path))]
    except OSError:
        return "could not be read"
    if ".git" in names:
        return "it holds a .git folder"
    for pat in PROJECT_FILES:
        hit = next((n for n in names if fnmatch.fnmatchcase(n, pat)), None)
        if hit:
            return f"it holds {hit}, so it looks like source code"
    return None


def match(name: str, here_files: set[str], kind: str, extra: list[str]) -> tuple[str, str] | None:
    """(kind, reason) if the folder `name` inside a folder holding `here_files` is a build artifact."""
    low = name.lower()
    for pattern, markers, k in RULES:
        if kind != "All kinds" and k != kind:
            continue
        if not fnmatch.fnmatchcase(low, pattern.lower()):
            continue
        if markers is ALWAYS:
            return k, "cache or output folder of the tool"
        for m in markers:
            hit = next((f for f in here_files if fnmatch.fnmatchcase(f.lower(), m.lower())), None)
            if hit:
                return k, f"next to {hit}"
    for e in extra:
        if low == e.lower():
            return "Extra", "named in extra folder names"
    return None


def find(folder: Path, kind: str = "All kinds", extra: list[str] | None = None) -> tuple[list[dict], int]:
    """Artifact folders under folder (not inside each other), and how many links/unreadable folders were skipped."""
    if kind not in KINDS:
        fail("Choose which kinds of folders to look for.")
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    extra = extra or []
    found: list[dict] = []
    skipped = 0

    def on_error(_e):
        nonlocal skipped
        skipped += 1

    for dirpath, dirs, files in os.walk(folder, onerror=on_error):
        here = set(files)
        keep = []
        for d in sorted(dirs, key=str.lower):
            full = os.path.join(dirpath, d)
            if is_link(full):
                skipped += 1
                continue
            if d.lower() in NEVER_ENTER:
                continue
            hit = match(d, here, kind, extra)
            if hit and (hit[1].startswith("next to") or hit[0] == "Extra"):
                doubt = looks_like_source(full)
                if doubt:
                    found.append({"path": full, "kind": hit[0], "why": f"left alone: {doubt}", "keep": True})
                    keep.append(d)
                    continue
            if hit:
                found.append({"path": full, "kind": hit[0], "why": hit[1], "keep": False})  # not entered: it all goes
            else:
                keep.append(d)
        dirs[:] = keep
    return found, skipped


# ---------- walking and removing without ever following links ----------

FILE_ATTRIBUTE_DIRECTORY = 0x10
IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003  # a Windows junction


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    """A symlink or a Windows junction. os.walk and scandir walk into junctions, so they are checked by hand:
    following one could count, or delete, files that live outside the chosen folder."""
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return is_link_stat(st)  # symlinks (also by their Windows tag) and junctions / mount points


def long_path(path: str) -> str:
    """On Windows, \\\\?\\ lets deep paths (common in node_modules) go past the old 260-character limit."""
    if os.name != "nt":
        return path
    p = os.path.abspath(path)
    if p.startswith("\\\\?\\"):
        return p
    return "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p


def tree_size(path: str) -> tuple[int, int]:
    """(bytes, files) of the regular files under path; links and junctions inside are not followed."""
    total = files = 0
    stack = [long_path(path)]
    while stack:
        here = stack.pop()
        try:
            entries = list(os.scandir(here))
        except OSError:
            continue
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if is_link(e.path, st):
                continue
            if stat_mod.S_ISDIR(st.st_mode):
                stack.append(e.path)
            elif stat_mod.S_ISREG(st.st_mode):
                total += st.st_size
                files += 1
    return total, files


def _unlink(p: str) -> None:
    try:
        os.unlink(p)
    except PermissionError:
        os.chmod(p, stat_mod.S_IWRITE)  # read-only files (common in .git and npm caches) need this on Windows
        os.unlink(p)


def remove_tree(path: str) -> list[str]:
    """Delete a folder and everything in it. A link or junction inside is removed as a link only: the folder
    it points to is never entered or touched. Returns the problems (empty if all went)."""
    problems: list[str] = []
    root = long_path(path)
    try:
        st = os.lstat(root)
    except OSError as e:
        return [f"{path}: {e.strerror or e}"]
    if is_link(root, st):
        return [f"{path} is a link or junction, so it was left alone"]
    order: list[str] = []
    stack = [root]
    while stack:
        here = stack.pop()
        order.append(here)
        try:
            entries = list(os.scandir(here))
        except OSError as e:
            problems.append(f"{here}: {e.strerror or e}")
            continue
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
                if is_link(e.path, st):
                    if os.name == "nt" and getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_DIRECTORY:
                        os.rmdir(e.path)   # removes the junction/directory link itself, not its target
                    else:
                        os.unlink(e.path)
                elif stat_mod.S_ISDIR(st.st_mode):
                    stack.append(e.path)
                else:
                    _unlink(e.path)
            except OSError as err:
                problems.append(f"{e.name}: {err.strerror or err}")
    file_problems = bool(problems)
    for d in reversed(order):  # deepest first
        try:
            os.rmdir(d)
        except OSError as err:
            if not file_problems:  # otherwise 'not empty' just repeats the file that could not go
                problems.append(f"{os.path.basename(d) or d}: {err.strerror or err}")
                file_problems = True
    return problems
