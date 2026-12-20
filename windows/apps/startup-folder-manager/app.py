"""Startup Folder Manager — see what Windows' Startup folders open at sign-in; add, remove and put back items."""
import base64
import os
import subprocess

import core
from smallapps_win.spec import Input, fail

# Values reach PowerShell as environment variables, never inside the script text.
MAKE_SCRIPT = (
    "$ErrorActionPreference = 'Stop'; try { $s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:SA_LNK); "
    "$s.TargetPath = $env:SA_TARGET; $s.Arguments = $env:SA_ARGS; $s.WorkingDirectory = $env:SA_DIR; $s.Save() } "
    "catch { [Console]::Error.WriteLine($_.Exception.Message); exit 1 }")


def _need_windows():
    if os.name != "nt":
        fail("Startup Folder Manager works with Windows' Startup folders; it works on Windows only.")


class WindowsTools:
    default_keep = os.path.join(os.path.expanduser("~"), "Documents", "Removed startup items")

    @staticmethod
    def folders():
        _need_windows()
        return [(core.USER, os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")),
                (core.COMMON, os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"),
                                           r"Microsoft\Windows\Start Menu\Programs\StartUp"))]

    @staticmethod
    def approved(scope):
        import winreg as wr
        hive = wr.HKEY_CURRENT_USER if scope == core.USER else wr.HKEY_LOCAL_MACHINE
        out = {}
        try:
            with wr.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder") as k:
                i = 0
                while True:
                    try:
                        name, data, _ = wr.EnumValue(k, i)
                    except OSError:
                        break
                    out[name] = data
                    i += 1
        except OSError:
            pass
        return out

    @staticmethod
    def exists(path):
        return os.path.exists(path)

    @staticmethod
    def drive_present(root):
        return os.path.isdir(root)

    @staticmethod
    def make_shortcut(lnk, target, arguments, workdir):
        _need_windows()
        enc = base64.b64encode(MAKE_SCRIPT.encode("utf-16-le")).decode("ascii")
        env = dict(os.environ, SA_LNK=str(lnk), SA_TARGET=target, SA_ARGS=arguments, SA_DIR=workdir)
        try:
            done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                                  capture_output=True, timeout=60, env=env,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired) as e:
            return str(e)
        if done.returncode != 0:
            return " ".join((done.stderr or b"").decode("utf-8", errors="replace").split())[:200] or "PowerShell failed"
        return ""


def _removed(v):
    keep = str(v.get("keep") or "").strip().strip('"') or WindowsTools.default_keep
    try:
        return sorted((e for e in os.scandir(keep) if e.is_file()), key=lambda e: e.name.lower())
    except OSError:
        return []


def confirm(v: dict):
    if v.get("action") in (None, core.LIST) or v.get("dry_run"):
        return None
    from pathlib import Path
    items = core.scan(WindowsTools, dict(os.environ))
    keep = str(v.get("keep") or "").strip().strip('"') or WindowsTools.default_keep
    return core.describe(v, items, [Path(e.path) for e in _removed(v)], keep)


def compute(v: dict):
    _need_windows()
    return core.run(v, WindowsTools, dict(os.environ))


SPEC = {
    "slug": "startup-folder-manager",
    "name": "Startup Folder Manager",
    "tagline": "Manage startup shortcuts",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("item", "Item", help="Remove: its number or name in the list. Put back: its name in the removed folder"),
        Input("target", "Add: program or file to open at sign-in", "file",
              filetypes=[("Programs and files", "*.*")]),
        Input("name", "Add: shortcut name", help="Empty = the program's name"),
        Input("arguments", "Add: arguments (optional)", help="e.g. --minimized"),
        Input("scope", "Add / Put back: Startup folder of", "select", value=core.USER, options=core.SCOPES),
        Input("keep", "Keep removed items in", "folder", help="Empty = Documents\\Removed startup items"),
        Input("dry_run", "Only show what would be done", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
