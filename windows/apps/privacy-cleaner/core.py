"""Privacy Cleaner core: clear the traces Windows keeps of what this account opened recently.

What it can clear (each is a tick box; a dry run that only lists is the default):
  Recent files list      %APPDATA%\\Microsoft\\Windows\\Recent (the shortcuts behind "Recent files" in Explorer
                         and Office's %APPDATA%\\Microsoft\\Office\\Recent); the files themselves are not touched
  Jump lists             ...\\Recent\\AutomaticDestinations and CustomDestinations: the recent lists on taskbar
                         and Start icons. Pinned items in those lists go too, so this is off by default
  Temp files             your own temp folder (%TEMP%), only files older than the days you choose
  Thumbnail cache        %LOCALAPPDATA%\\Microsoft\\Windows\\Explorer\\thumbcache_*.db (small pictures of your
                         photos and documents); Explorer keeps them open, so most are cleared only after a restart
  Error reports          %LOCALAPPDATA%\\Microsoft\\Windows\\WER\\ReportArchive and ReportQueue (crash reports,
                         which can hold bits of what was open)
  Typed history          the registry lists of what was typed in the Run box (RunMRU) and Explorer's address
                         bar (TypedPaths), and Explorer's recent-documents list (RecentDocs), all under
                         HKEY_CURRENT_USER; Windows starts new empty lists by itself
Only this account is touched: every file must be inside the user's own folder (%USERPROFILE%) and only
HKEY_CURRENT_USER keys are deleted (with `reg delete <key> /f`, built here from fixed key names). Files in use
are skipped and reported, links and junctions are never followed, and nothing goes outside the user folder.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from smallapps_win.files import WalkStats, is_link, walk_files
from smallapps_win.spec import fail, human_size, number

RECENT, JUMP, TEMP, THUMBS, WER, TYPED = ("Recent files list", "Jump lists", "Temp files", "Thumbnail cache",
                                          "Error reports", "Typed history (registry)")
EXPLORER = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer"
REG_KEYS = [("Run box history", EXPLORER + r"\RunMRU"), ("Explorer address bar history", EXPLORER + r"\TypedPaths"),
            ("Explorer recent documents list", EXPLORER + r"\RecentDocs")]
DAY = 86400
MAX_DAYS = 3650


@dataclass
class Item:
    what: str
    path: str
    size: int = 0
    registry: bool = False
    count: int = 1
    result: str = ""


def _norm(p) -> str:
    return os.path.normcase(os.path.abspath(str(p))).rstrip("\\/")


def _real(p) -> str:
    """The real path: Windows short names (C:\\Users\\ALIKHA~1) made long, links and junctions followed."""
    return os.path.normcase(os.path.realpath(os.path.abspath(str(p)))).rstrip("\\/")


def inside(child, parent) -> bool:
    """True when child really is below parent (after short names, links and junctions are resolved)."""
    c, p = _real(child), _real(parent)
    return c.startswith(p + os.sep)


def days(value) -> float:
    s = str(value).strip()
    return number(s or "0", "Only temp files older than (days)", minimum=0, maximum=MAX_DAYS)


def _files_in(folder: Path, recursive: bool, stats: WalkStats, pattern: str | None = None) -> list[Path]:
    if not folder.is_dir() or is_link(folder):
        return []
    rx = re.compile(pattern, re.I) if pattern else None
    return [p for p in walk_files(folder, recursive, stats=stats)
            if p.name.lower() != "desktop.ini" and (rx is None or rx.fullmatch(p.name))]


def _size(p: Path) -> int:
    try:
        return os.lstat(p).st_size
    except OSError:
        return 0


def gather(env: dict, chosen: list[str], older_days: float, now: float, stats: WalkStats) -> tuple[list[Item], list[str]]:
    """Every file (and registry list) that would be cleared, and notes on what was left alone."""
    if not chosen:
        fail("Tick at least one thing to clear.")
    home = env.get("USERPROFILE")
    roaming, local = env.get("APPDATA"), env.get("LOCALAPPDATA")
    if not home or not roaming or not local:
        fail("Your Windows user folder could not be found (USERPROFILE, APPDATA, LOCALAPPDATA). "
             "This app works on Windows.")
    items, notes = [], []
    recent = Path(roaming, "Microsoft", "Windows", "Recent")

    def add(what: str, paths: list[Path]):
        for p in paths:
            items.append(Item(what, str(p), _size(p)))

    if RECENT in chosen:
        add(RECENT, _files_in(recent, False, stats))
        add(RECENT, _files_in(Path(roaming, "Microsoft", "Office", "Recent"), False, stats))
    if JUMP in chosen:
        add(JUMP, _files_in(recent / "AutomaticDestinations", False, stats))
        add(JUMP, _files_in(recent / "CustomDestinations", False, stats))
    if TEMP in chosen:
        t = env.get("TEMP") or env.get("TMP") or str(Path(local, "Temp"))
        tp = Path(t)
        if not inside(tp, home):
            notes.append(f"Your temp folder {tp} is outside your user folder, so it was left alone.")
        elif not re.search(r"te?mp", tp.name, re.I):
            notes.append(f'Your temp folder "{tp}" does not look like a temp folder, so it was left alone.')
        else:
            for p in _files_in(tp, True, stats):
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                newest = max(st.st_mtime, getattr(st, "st_birthtime", 0) or 0)
                if now - newest >= older_days * DAY:
                    items.append(Item(TEMP, str(p), st.st_size))
    if THUMBS in chosen:
        add(THUMBS, _files_in(Path(local, "Microsoft", "Windows", "Explorer"), False, stats,
                              r"thumbcache_.*\.db"))
    if WER in chosen:
        for sub in ("ReportArchive", "ReportQueue"):
            add(WER, _files_in(Path(local, "Microsoft", "Windows", "WER", sub), True, stats))
    kept = [i for i in items if not inside(i.path, home)]
    if kept:
        notes.append(f"{len(kept)} item(s) outside your user folder were left alone.")
    return [i for i in items if inside(i.path, home)], notes


# ---------- registry (HKEY_CURRENT_USER only) ----------

def count_values(reg_query_output: str) -> list[str]:
    """Data of the values in `reg query <key> /s` output, leaving out the MRUList / MRUListEx order lists.

    HKEY_CURRENT_USER\\Software\\...\\RunMRU
        a    REG_SZ    cmd\\1
        MRUList    REG_SZ    ba
    """
    out = []
    for line in str(reg_query_output or "").splitlines():
        m = re.match(r"^\s{2,}(.*?)\s{2,}(REG_[A-Z_]+)\s{2,}(.*)$", line) or \
            re.match(r"^\s{2,}(.*?)\s{2,}(REG_[A-Z_]+)\s*$", line)
        if not m:
            continue
        name = m.group(1).strip()
        if name.lower() in ("mrulist", "mrulistex", "(default)", "(standard)", "(par défaut)", "(predeterminado)"):
            continue
        data = m.group(3).strip() if m.lastindex and m.lastindex >= 3 else ""
        out.append(re.sub(r"\\1$", "", data) if m.group(2) == "REG_SZ" else f"{name} ({m.group(2)})")
    return out


def reg_delete_command(key: str) -> list[str]:
    """['reg', 'delete', key, '/f'] for one of the fixed HKCU keys above (never a typed key)."""
    if key not in {k for _, k in REG_KEYS}:
        fail("Only the listed history keys of HKEY_CURRENT_USER can be cleared.")
    return ["reg", "delete", key, "/f"]


def registry_items(reg) -> list[Item]:
    """reg.query(key) -> (exit code, output); a missing key (non-zero exit) means an empty list."""
    out = []
    for label, key in REG_KEYS:
        code, text = reg.query(key)
        vals = count_values(text) if code == 0 else []
        if vals:
            out.append(Item(TYPED, f"{label}: {key}", 0, True, len(vals)))
    return out


def clear_files(items: list[Item]) -> None:
    for it in items:
        if it.registry:
            continue
        p = Path(it.path)
        try:
            if is_link(p) and os.path.lexists(p):
                it.result = "skipped: a link"
                continue
            os.unlink(p)
            it.result = "cleared"
        except FileNotFoundError:
            it.result = "cleared"
        except PermissionError:
            it.result = "skipped: in use (try again after a restart)"
        except OSError as e:
            it.result = f"skipped: {e.strerror or e}"


def clear_registry(items: list[Item], reg) -> None:
    for it in items:
        if not it.registry:
            continue
        key = it.path.split(": ", 1)[1]
        code, text = reg.run(reg_delete_command(key))
        it.result = "cleared" if code == 0 else f"skipped: {text.strip() or 'reg delete failed'}"


def remove_empty_dirs(folder: Path) -> int:
    """Remove empty subfolders below `folder` (not the folder itself), never through links."""
    removed = 0

    def visit(d: Path) -> bool:
        nonlocal removed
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
                    removed += 1
                    continue
                except OSError:
                    pass
            empty = False
        return empty

    if folder.is_dir() and not is_link(folder):
        visit(folder)
    return removed


def summary(items: list[Item]) -> list[list]:
    """One row per kind: what, how many, size."""
    rows: dict[str, list] = {}
    for it in items:
        r = rows.setdefault(it.what, [it.what, 0, 0])
        r[1] += it.count
        r[2] += it.size
    return [[w, n, human_size(s)] for w, n, s in rows.values()]
