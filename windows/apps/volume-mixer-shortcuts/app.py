"""Volume Mixer Shortcuts — set each app's volume and mute, apply a saved mix, and put mixes on hotkeys."""
import base64
import os
import subprocess

import core
from smallapps_win.hotkeys import HotkeyListener
from smallapps_win.spec import Input, fail

REAL = False   # True only when the app itself runs (not when tests load this file): then hotkeys are registered
SHORTCUTS = ("Ctrl+Alt+F9: master = -10\nCtrl+Alt+F10: master = +10\nCtrl+Alt+F11: chrome = toggle\n"
             "Ctrl+Alt+F12: zoom = 100, chrome = 20, spotify = mute")


def _windows():
    if os.name != "nt":
        fail("Volume Mixer Shortcuts changes Windows' own volume mixer; it works on Windows only.")


def apply(ops):
    """Run the changes (none = only read) through Windows Core Audio and describe the mixer afterwards."""
    _windows()
    encoded = base64.b64encode(core.script(ops).encode("utf-16-le")).decode("ascii")
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                               "-EncodedCommand", encoded], capture_output=True, timeout=60,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        fail("Windows did not answer within 60 seconds. Try again.")
    except OSError as e:
        fail(f"Windows PowerShell could not run ({e}).")
    return core.report(ops, (done.stdout or b"").decode("utf-8", errors="replace"))


def confirm(v: dict):
    ops = core.ops_for(v)
    if not ops or not v.get("ask"):
        return None
    return "Change the volume?\n\n" + "\n".join(o.text() for o in ops)


def compute(v: dict):
    if v.get("action") not in core.ACTIONS:
        fail("Choose what to do.")
    return apply(core.ops_for(v))


def make_view(values: dict):
    shortcuts = core.parse_shortcuts(values.get("shortcuts"))
    real = REAL and os.name == "nt"
    return core.ShortcutsView(shortcuts, listener_factory=HotkeyListener if real else None,
                              apply=apply if real else None)


SPEC = {
    "slug": "volume-mixer-shortcuts",
    "name": "Volume Mixer Shortcuts",
    "tagline": "Per-app volume control",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.SHOW, options=core.ACTIONS),
        Input("app", "App", value="chrome", help="Its program name as Show apps lists it, like chrome, spotify, Zoom"),
        Input("level", "Volume (%)", "number", value="30", help="0 to 100, for an app or the master volume"),
        Input("mix", "Mix", "multiline", value="zoom = 100\nchrome = 20\nspotify = mute",
              help="One change per line or separated by commas: app = 50, app = +10 / -10, app = mute / unmute / "
                   "toggle, master = 40"),
        Input("shortcuts", "Shortcuts (for the shortcuts window)", "multiline", value=SHORTCUTS,
              help="One per line: hotkey: changes. They work while the shortcuts window is open"),
        Input("ask", "Ask before changing", "check", value=True),
    ],
    "compute": compute,
    "confirm": confirm,
    "live": make_view,
    "live_button": "Start shortcuts",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    REAL = True
    run(SPEC)
