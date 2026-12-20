"""Hotkey Launcher — open programs, folders, files and web pages with your own keyboard shortcuts."""
import os
import subprocess
from pathlib import Path

import core
from smallapps_win.hotkeys import HotkeyListener
from smallapps_win.spec import Input, fail

REAL = False   # True only when the app itself runs (not when tests load this file): then hotkeys are registered
TARGETS = [("Programs and shortcuts", "*.exe *.lnk *.url *.bat *.cmd"), ("All files", "*.*")]


def exists(path: str) -> bool:
    return os.path.exists(path)


def launch(entry: dict) -> None:
    how, parts = core.launch_plan(entry)
    try:
        if how == "run":
            # the program and its arguments, no command shell; it starts in its own folder
            subprocess.Popen(parts, cwd=os.path.dirname(parts[0]) or None, close_fds=True)
        else:
            os.startfile(parts[0])          # what double-clicking it in Explorer does (web pages: the browser)
    except OSError as e:
        fail(f"Windows could not open it ({e.strerror or e})")


def compute(v: dict):
    return core.run(v, exists)


def make_view(values: dict):
    book = Path(str(values.get("book") or "").strip().strip('"'))   # checked by the window, which says what is wrong
    real = REAL and os.name == "nt"
    return core.LauncherView(book, listener_factory=HotkeyListener if real else None,
                             launch=launch if real else None, exists=exists)


SPEC = {
    "slug": "hotkey-launcher",
    "name": "Hotkey Launcher",
    "tagline": "Open apps with keyboard shortcuts",
    "button": "Go",
    "inputs": [
        Input("book", "Hotkey list (.csv)", "file", value=str(Path.home() / "Documents" / "Hotkeys.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Hotkeys are added to the end of this file. Type a new name to start a new list"),
        Input("action", "What to do", "select", value=core.SHOW, options=core.ACTIONS),
        Input("hotkey", "Hotkey", value="Ctrl+Alt+N",
              help="Like Ctrl+Alt+N, Win+Shift+D or Ctrl+Alt+F5. Use two modifier keys"),
        Input("target", "Opens", "file", filetypes=TARGETS,
              help="A program, shortcut, document or folder (full path), or a web address starting with https://"),
        Input("args", "Arguments (optional, programs only)",
              help='Passed to the program as typed, e.g. --new-window or "C:\\My file.txt"'),
    ],
    "compute": compute,
    "live": make_view,
    "live_button": "Open launcher window",
    "form_button": "Edit hotkeys…",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    REAL = True
    run(SPEC)
