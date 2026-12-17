"""Registry Backup Tool — save registry keys to .reg files with Windows' own reg.exe, checked and dated."""
import os
import platform
import subprocess
from datetime import datetime

import core
from smallapps_win.spec import Input, fail


def _is_64bit_windows():
    return platform.machine().upper() in ("AMD64", "ARM64") or bool(os.environ.get("PROCESSOR_ARCHITEW6432"))


class WindowsTools:
    view64 = os.name == "nt" and _is_64bit_windows()

    @staticmethod
    def export(args):
        if os.name != "nt":
            fail("Registry Backup Tool uses Windows' reg.exe; it works on Windows only.")
        try:
            done = subprocess.run(args, capture_output=True, timeout=600, stdin=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except FileNotFoundError:
            fail("reg.exe was not found on this PC.")
        except subprocess.TimeoutExpired:
            return 1, "reg.exe took longer than 10 minutes (the key may be very large)"
        except OSError as e:
            return 1, str(e)
        text = (done.stdout or b"") + (done.stderr or b"")
        try:
            msg = text.decode("utf-8")
        except UnicodeDecodeError:
            msg = text.decode("oem" if os.name == "nt" else "latin-1", errors="replace")
        return done.returncode, msg


def compute(v: dict):
    return core.run(v, WindowsTools, datetime.now())


SPEC = {
    "slug": "registry-backup-tool",
    "name": "Registry Backup Tool",
    "tagline": "Back up registry keys",
    "button": "Back up",
    "inputs": [
        Input("preset", "What to back up", "select", value=core.TYPED, options=list(core.PRESETS)),
        Input("keys", "Registry keys (one per line, added to the set above)", "multiline",
              value="HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run",
              help="e.g. HKCU\\Software\\7-Zip, or paste a key from Regedit's address bar"),
        Input("folder", "Keep the backups in", "folder",
              help="A new dated folder is made inside it; nothing is ever overwritten"),
        Input("combine", "Also join them into one .reg file", "check", value=False),
        Input("dry_run", "Only show what would be saved", "check", value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
