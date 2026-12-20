"""Browser History Cleaner core: find and clear the browsing history (and, if chosen, cache, cookies or saved
passwords) of the browsers installed for this Windows account.

What is cleared is whole files and folders the browser makes again by itself when it next starts, so no
browser database is edited:
  Chrome, Edge, Brave, Vivaldi, Opera (all Chromium based), in each profile:
    history     History (also the list of downloads), Visited Links, Top Sites, Shortcuts, Favicons,
                Network Action Predictor, History Provider Cache (and their -journal files)
    cache       the Cache, Code Cache and GPUCache folders
    cookies     Network\\Cookies (and the older Cookies file): signs you out of websites
    passwords   Login Data, Login Data For Account: the browser's saved passwords on this PC
  Firefox:
    cache       the cache2 folder;  cookies: cookies.sqlite
    history is NOT cleared: Firefox keeps history and bookmarks in the same file (places.sqlite), which
    cannot be cleared from outside without editing it; use Firefox's own Ctrl+Shift+Delete instead.
Safety: a dry run (a list of what would go) is the default; only this account's own profile folder is
touched; a browser that is running is skipped (its files are in use and it would write them back); links
and junctions are never followed; saved passwords only when that box is ticked.
"""
from __future__ import annotations

import csv
import io
import os
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.files import WalkStats, is_link, walk_files
from smallapps_win.spec import fail, human_size

HISTORY, CACHE, COOKIES, PASSWORDS = "history", "cache", "cookies", "saved passwords"
ALL = "All installed browsers"


@dataclass(frozen=True)
class Browser:
    name: str
    exe: str
    root_var: str          # LOCALAPPDATA or APPDATA
    rel: tuple             # path below it
    single_profile: bool = False   # Opera: the folder itself is the profile
    cache_var: str = ""    # Opera keeps its cache under LOCALAPPDATA


CHROMIUM = [
    Browser("Google Chrome", "chrome.exe", "LOCALAPPDATA", ("Google", "Chrome", "User Data")),
    Browser("Microsoft Edge", "msedge.exe", "LOCALAPPDATA", ("Microsoft", "Edge", "User Data")),
    Browser("Brave", "brave.exe", "LOCALAPPDATA", ("BraveSoftware", "Brave-Browser", "User Data")),
    Browser("Vivaldi", "vivaldi.exe", "LOCALAPPDATA", ("Vivaldi", "User Data")),
    Browser("Opera", "opera.exe", "APPDATA", ("Opera Software", "Opera Stable"), True, "LOCALAPPDATA"),
]
FIREFOX = Browser("Mozilla Firefox", "firefox.exe", "APPDATA", ("Mozilla", "Firefox", "Profiles"))
BROWSERS = CHROMIUM + [FIREFOX]
CHOICES = [ALL] + [b.name for b in BROWSERS]

CHROMIUM_FILES = {
    HISTORY: ["History", "History-journal", "Visited Links", "Top Sites", "Top Sites-journal", "Shortcuts",
              "Shortcuts-journal", "Favicons", "Favicons-journal", "Network Action Predictor",
              "Network Action Predictor-journal", "History Provider Cache"],
    COOKIES: ["Network/Cookies", "Network/Cookies-journal", "Cookies", "Cookies-journal"],
    PASSWORDS: ["Login Data", "Login Data-journal", "Login Data For Account", "Login Data For Account-journal"],
}
CHROMIUM_DIRS = {CACHE: ["Cache", "Code Cache", "GPUCache"]}
FIREFOX_FILES = {COOKIES: ["cookies.sqlite", "cookies.sqlite-wal", "cookies.sqlite-shm"]}
FIREFOX_DIRS = {CACHE: ["cache2"]}


@dataclass
class Target:
    browser: str
    profile: str
    what: str
    path: Path
    is_dir: bool
    size: int = 0
    files: int = 0
    result: str = ""
    paths: list[Path] = field(default_factory=list)  # for folders: the files inside


def _norm(p) -> str:
    return os.path.normcase(os.path.abspath(str(p))).rstrip("\\/")


def _real(p) -> str:
    """The real path: Windows short names (C:\\Users\\ALIKHA~1) made long, links and junctions followed."""
    return os.path.normcase(os.path.realpath(os.path.abspath(str(p)))).rstrip("\\/")


def inside(child, parent) -> bool:
    """True when child really is below parent (after short names, links and junctions are resolved)."""
    c, p = _real(child), _real(parent)
    return c.startswith(p + os.sep)


def running(tasklist_csv: str) -> set[str]:
    """Program names from `tasklist /fo csv /nh` ("chrome.exe","1234","Console","1","123,456 K"), lower case.
    Lines that are not CSV rows (such as 'INFO: No tasks are running', in any language) are ignored."""
    out = set()
    for row in csv.reader(io.StringIO(str(tasklist_csv or ""))):
        if len(row) >= 2 and row[0].strip().lower().endswith(".exe"):
            out.add(row[0].strip().lower())
    return out


def profiles(b: Browser, env: dict) -> list[tuple[str, Path, Path]]:
    """(profile name, profile folder, cache folder) for each profile of browser b found on this account."""
    base = env.get(b.root_var)
    if not base:
        return []
    root = Path(base, *b.rel)
    if not root.is_dir() or is_link(root):
        return []
    if b.single_profile:
        cache_base = Path(env[b.cache_var], *b.rel) if env.get(b.cache_var) else root
        return [("Default", root, cache_base)]
    out = []
    try:
        entries = sorted(os.scandir(root), key=lambda e: e.name.lower())
    except OSError:
        return []
    for e in entries:
        p = Path(e.path)
        if is_link(p) or not e.is_dir(follow_symlinks=False):
            continue
        if b is FIREFOX:
            local = Path(env["LOCALAPPDATA"], *b.rel, e.name) if env.get("LOCALAPPDATA") else p
            if (p / "prefs.js").is_file() or (p / "places.sqlite").is_file():
                out.append((e.name, p, local))
        elif (p / "Preferences").is_file() and e.name not in ("System Profile",):
            out.append((e.name, p, p))
    return out


def _dir_files(d: Path, stats: WalkStats) -> list[Path]:
    return list(walk_files(d, True, stats=stats))


def plan(env: dict, choice: str, what: list[str], stats: WalkStats) -> tuple[list[Target], list[str]]:
    """Everything that would be cleared, and notes about browsers that were found but left out."""
    if choice not in CHOICES:
        fail("Choose a browser.")
    if not what:
        fail("Tick at least one thing to clear (history, cache, cookies or saved passwords).")
    home = env.get("USERPROFILE")
    if not home or not env.get("LOCALAPPDATA"):
        fail("Your Windows user folder could not be found (USERPROFILE / LOCALAPPDATA). This app works on Windows.")
    targets, notes = [], []
    for b in BROWSERS:
        if choice not in (ALL, b.name):
            continue
        found = profiles(b, env)
        if not found:
            if choice == b.name:
                notes.append(f"{b.name} was not found for this Windows account.")
            continue
        firefox = b is FIREFOX
        if firefox and HISTORY in what:
            notes.append("Firefox history was not cleared: Firefox keeps history and bookmarks in one file, which "
                         "this app cannot change safely. Use Firefox's Ctrl+Shift+Delete for history.")
        if firefox and PASSWORDS in what:
            notes.append("Firefox saved passwords are not touched by this app (use Firefox's Passwords page).")
        files = FIREFOX_FILES if firefox else CHROMIUM_FILES
        dirs = FIREFOX_DIRS if firefox else CHROMIUM_DIRS
        for prof, folder, cache_folder in found:
            for kind in what:
                for rel in files.get(kind, []):
                    p = folder.joinpath(*rel.split("/"))
                    try:
                        st = os.lstat(p)
                    except OSError:
                        continue
                    if is_link(p) or not p.is_file():
                        continue
                    targets.append(Target(b.name, prof, kind, p, False, st.st_size, 1))
                for rel in dirs.get(kind, []):
                    p = cache_folder.joinpath(*rel.split("/"))
                    if not p.is_dir() or is_link(p):
                        continue
                    t = Target(b.name, prof, kind, p, True)
                    t.paths = _dir_files(p, stats)
                    t.files = len(t.paths)
                    t.size = sum(_size(x) for x in t.paths)
                    if t.files:
                        targets.append(t)
    outside = [t for t in targets if not inside(t.path, home)]
    for t in outside:
        notes.append(f"{t.path} is outside your user folder, so it was left alone.")
    return [t for t in targets if inside(t.path, home)], notes


def _size(p: Path) -> int:
    try:
        return os.lstat(p).st_size
    except OSError:
        return 0


def clear(targets: list[Target], busy: set[str]) -> None:
    """Delete each target unless its browser is running. Folders are emptied (files inside, then the empty
    subfolders); the folder itself stays for the browser to use."""
    exe = {b.name: b.exe for b in BROWSERS}
    for t in targets:
        if exe[t.browser] in busy:
            t.result = f"skipped: {t.browser} is running; close it and try again"
            continue
        if not t.is_dir:
            t.result = _unlink(t.path)
            continue
        gone = failed = 0
        for f in t.paths:
            r = _unlink(f, inside_of=t.path)
            gone += r == "cleared"
            failed += r.startswith("could not") or r.startswith("skipped")
        _remove_empty(t.path)
        t.result = f"cleared {gone:,} file(s)" + (f", {failed:,} in use or locked" if failed else "")


def _unlink(p: Path, inside_of: Path | None = None) -> str:
    if inside_of is not None and not inside(p, inside_of):
        return "skipped: outside the folder"
    try:
        if is_link(p):
            return "skipped: a link"
        os.unlink(p)
        return "cleared"
    except FileNotFoundError:
        return "cleared"
    except PermissionError:
        return "could not delete: in use (is the browser still running in the background?)"
    except OSError as e:
        return f"could not delete ({e.strerror or e})"


def _remove_empty(folder: Path) -> None:
    def visit(d: Path) -> bool:
        try:
            entries = list(os.scandir(d))
        except OSError:
            return False
        empty = True
        for e in entries:
            if is_link(e.path) or not e.is_dir(follow_symlinks=False):
                empty = False
                continue
            if visit(Path(e.path)):
                try:
                    os.rmdir(e.path)
                    continue
                except OSError:
                    pass
            empty = False
        return empty

    visit(folder)


def describe(targets: list[Target]) -> str:
    by: dict[tuple, list[Target]] = {}
    for t in targets:
        by.setdefault((t.browser, t.what), []).append(t)
    return "\n".join(f"  {b}: {w} ({human_size(sum(t.size for t in ts))})" for (b, w), ts in by.items())
