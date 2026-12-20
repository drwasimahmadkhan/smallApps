"""Quick Notes Hotkey — press a hotkey anywhere in Windows to pop up a note window; saved notes go to a text file."""
import os
from pathlib import Path

import core
from smallapps_win.hotkeys import HotkeyListener, bring_to_front, parse_hotkey
from smallapps_win.spec import Input, InputError

SLUG = "quick-notes-hotkey"
REAL = False            # True only when the app itself runs (not when tests load this file)
_listener = {"now": None}


def _window():
    from smallapps_win import live
    return live._windows.get(SLUG)


def show() -> None:
    w = _window()
    if w is not None:
        bring_to_front(w.win, focus=w.box)


def hide() -> None:
    w = _window()
    if w is not None:
        w.win.iconify()


def compute(v: dict):
    from datetime import datetime
    return core.run(v, datetime.now())


def make_view(values: dict):
    problem, hk, path = "", None, None
    try:
        hk = parse_hotkey(values.get("hotkey"), "Hotkey")
    except InputError as e:
        problem = str(e)
    try:
        path = core.notes_path(values.get("file"), must_exist=False)
    except InputError as e:
        problem = problem or str(e)
    old = _listener["now"]
    if old is not None:                 # the window is opened again with new settings: free the old hotkey
        old.stop()
        _listener["now"] = None
    listener = None
    if REAL and os.name == "nt" and hk is not None:
        listener = _listener["now"] = HotkeyListener([hk])
    return core.QuickNoteView(path, hk.text if hk else str(values.get("hotkey") or ""), listener=listener,
                              show=show if REAL else None, hide=hide if REAL else None, problem=problem)


SPEC = {
    "slug": SLUG,
    "name": "Quick Notes Hotkey",
    "tagline": "Pop up a note with a hotkey",
    "button": "Go",
    "inputs": [
        Input("file", "Notes file (.txt)", "file", value=str(Path.home() / "Documents" / "Quick notes.txt"),
              filetypes=core.FILETYPES, new_ok=True,
              help="Each saved note is added to the end with its date and time. Type a new name to start a new file"),
        Input("hotkey", "Hotkey", value="Win+Shift+N", help="Brings the note window up from any program, e.g. "
                                                           "Win+Shift+N or Ctrl+Alt+F9"),
        Input("action", "What to do", "select", value=core.RECENT, options=core.ACTIONS),
        Input("words", "Search for", help="For Search notes: notes that contain every word"),
        Input("count", "How many notes to show", "number", value="20", help="1 to 500, newest first"),
        Input("note", "Note", "multiline", help="For 'Add the note typed below'"),
    ],
    "compute": compute,
    "live": make_view,
    "live_button": "Open note window",
    "form_button": "Notes and settings…",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    REAL = True
    run(SPEC)
