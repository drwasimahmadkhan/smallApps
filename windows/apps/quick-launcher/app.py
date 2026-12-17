"""Quick Launcher — type a few letters (calc, word, vsc) and start the app, from the Start menu or your own folder."""
import base64
import os
import subprocess
import time
from pathlib import Path

import core
from smallapps_win.files import WalkStats, need_folder, walk_files
from smallapps_win.spec import Input, fail

LIST_SCRIPT = ("[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
               "ConvertTo-Json -Compress -InputObject @(Get-StartApps | Select-Object Name, AppID)")
_cache = {"key": None, "at": 0.0, "entries": None}
CACHE_SECONDS = 120


def _start_apps():
    encoded = base64.b64encode(LIST_SCRIPT.encode("utf-16-le")).decode("ascii")
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                              capture_output=True, timeout=30,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return []                 # older Windows without Get-StartApps: the Start menu folders still work
    if done.returncode != 0:
        return []
    return core.parse_start_apps((done.stdout or b"").decode("utf-8", errors="replace"))


def _start_menu_folders():
    out = []
    for env, where in (("ProgramData", "Start menu (all users)"), ("APPDATA", "Start menu (you)")):
        base = os.environ.get(env)
        if base:
            d = Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
            if d.is_dir():
                out.append((d, where))
    return out


def _entries(v):
    own = str(v.get("folder") or "").strip().strip('"')
    key = (own, bool(v.get("store", True)))
    if _cache["key"] == key and time.monotonic() - _cache["at"] < CACHE_SECONDS:
        return _cache["entries"]
    groups = []
    for d, where in _start_menu_folders():
        groups.append(core.from_files(list(walk_files(d, True, stats=WalkStats())), where))
    if own:
        folder = need_folder(own, "folder of your own shortcuts")
        groups.insert(0, core.from_files(list(walk_files(folder, True, stats=WalkStats())), folder.name or str(folder)))
    if v.get("store", True):
        groups.append(_start_apps())
    entries = core.merge(*groups)
    if not entries:
        fail("Nothing to launch was found in the Start menu or your folder.")
    _cache.update(key=key, at=time.monotonic(), entries=entries)
    return entries


def _chosen(v):
    """(matches, the entry to launch or None)."""
    entries = _entries(v)
    hits = core.rank(entries, v.get("query"), core.aliases(v.get("aliases")))
    by_number = core.pick(hits, v.get("number"))
    return hits, by_number or core.best(hits)


def _launch(entry):
    if entry["kind"] == "app":
        subprocess.Popen(core.launch_command(entry), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    else:
        p = Path(entry["target"])
        if not p.exists():
            fail(f"The shortcut {p.name} is gone. Press the button again to look again.")
        try:
            os.startfile(str(p))       # what double-clicking it in Explorer does
        except OSError as e:
            fail(f"Windows could not start {entry['name']} ({e.strerror or e}).")


def confirm(v: dict):
    if v.get("action") != core.LAUNCH or os.name != "nt":
        return None
    core.rank([], v.get("query"))       # empty typing is refused before the Start menu is read
    _, entry = _chosen(v)
    return core.needs_question(entry) if entry else None


def compute(v: dict):
    action = v.get("action")
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    if os.name != "nt":
        fail("Quick Launcher starts Windows apps; it works on Windows only.")
    if action == core.LIST_ALL:
        return core.everything(_entries(v))
    core.rank([], v.get("query"))
    hits, entry = _chosen(v)
    if not hits:
        fail(f'Nothing matches "{v.get("query", "").strip()}". Try fewer letters, or List everything.')
    if action == core.SEARCH:
        return core.table(hits, [("Matches", str(len(hits))), ("Best", hits[0]["name"])])
    if entry is None:
        return core.table(hits, [("Not started", "more than one app fits equally well"), ("Matches", str(len(hits)))],
                          "Type more letters, or put the result's number in 'Result number' and press the button.")
    _launch(entry)
    return core.table(hits, [("Started", entry["name"]),
                             ("From", "installed app" if entry["kind"] == "app" else entry["where"])])


SPEC = {
    "slug": "quick-launcher",
    "name": "Quick Launcher",
    "tagline": "Launch apps by typing",
    "button": "Launch",
    "inputs": [
        Input("query", "Type part of the app's name", value="calc",
              help="e.g. calc, word, vsc (Visual Studio Code), ntpd (Notepad)"),
        Input("action", "What to do", "select", value=core.LAUNCH, options=core.ACTIONS),
        Input("number", "Result number (optional)", "number", help="To start one of the listed matches by its number"),
        Input("aliases", "Your short names (optional)", "multiline", value="",
              help="One per line, like: ch = Google Chrome"),
        Input("folder", "Also search this folder (optional)", "folder",
              help="Your own shortcuts or portable programs (.lnk, .url, .exe, .bat)"),
        Input("store", "Include Microsoft Store apps", "check", value=True),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
