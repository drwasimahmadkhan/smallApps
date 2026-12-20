"""Environment Variables Editor — view, check and change PATH and other variables, with a backup first."""
import os
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input, fail

KEYS = {core.USER: ("HKEY_CURRENT_USER", r"Environment"),
        core.SYSTEM: ("HKEY_LOCAL_MACHINE", r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")}


class RegistryStore:
    """The real variables, in the Windows registry."""

    def __init__(self):
        import winreg
        self.w = winreg

    def _open(self, scope, write=False):
        hive, path = KEYS[scope]
        access = self.w.KEY_READ | (self.w.KEY_SET_VALUE if write else 0)
        return self.w.OpenKey(getattr(self.w, hive), path, 0, access)

    def read(self, scope):
        out = {}
        with self._open(scope) as k:
            i = 0
            while True:
                try:
                    name, data, typ = self.w.EnumValue(k, i)
                except OSError:
                    break
                if typ in (self.w.REG_SZ, self.w.REG_EXPAND_SZ):
                    out[name] = (str(data), core.EXPAND if typ == self.w.REG_EXPAND_SZ else core.PLAIN)
                i += 1
        return out

    def write(self, scope, name, value, kind):
        typ = self.w.REG_EXPAND_SZ if kind == core.EXPAND else self.w.REG_SZ
        with self._open(scope, write=True) as k:
            self.w.SetValueEx(k, name, 0, typ, value)
        _announce()

    def delete(self, scope, name):
        with self._open(scope, write=True) as k:
            self.w.DeleteValue(k, name)
        _announce()


def _announce():
    """Tell Explorer and other open programs that the environment changed (WM_SETTINGCHANGE)."""
    try:
        import ctypes
        from ctypes import wintypes
        result = wintypes.DWORD()
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000,
                                                 ctypes.byref(result))
    except Exception:
        pass


def confirm(v: dict):
    a = v.get("action")
    if a not in core.CHANGES:
        return None
    what = {core.SET: f"set {v.get('name', '').strip()}", core.DELETE: f"delete {v.get('name', '').strip()}",
            core.ADD: "add a folder to PATH", core.REMOVE: "remove a folder from PATH",
            core.CLEAN: "clean up PATH"}[a]
    return f"Change the {v.get('scope')} environment variables ({what})? The old value is saved to the backup file first."


def compute(v: dict):
    if os.name != "nt":
        fail("Environment variables are kept in the Windows registry; this app works on Windows only.")
    return core.run(v, RegistryStore(), datetime.now())


SPEC = {
    "slug": "environment-variables-editor",
    "name": "Environment Variables Editor",
    "tagline": "Edit PATH and variables safely",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.PATHS, options=core.ACTIONS),
        Input("scope", "Whose variables", "select", value=core.USER, options=core.SCOPES,
              help="User = only you, no admin needed. System = everyone; changing needs 'Run as administrator'"),
        Input("name", "Variable name", help="For Set or Delete, e.g. JAVA_HOME"),
        Input("value", "Value", help="For Set. Use %OTHER% to refer to another variable"),
        Input("folder", "Folder (for PATH)", "folder", help="For Add or Remove, e.g. C:\\Tools\\bin"),
        Input("where", "Add the folder", "select", value=core.WHERE[0], options=core.WHERE,
              help="At the start = found before other folders with the same program"),
        Input("drop_missing", "Clean up also removes folders that no longer exist", "check", value=False),
        Input("backup", "Backup file (old values are added here)", "savefile",
              value=str(Path.home() / "Documents" / "Environment variables backup.txt"),
              filetypes=[("Text file", "*.txt")], help="Lines are only ever added to this file"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
