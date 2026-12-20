"""Startup Apps Manager — see what starts with Windows and switch items on or off, as Task Manager does."""
import os
from datetime import datetime, timezone

import core
from smallapps_win.spec import Input, fail


def _winreg():
    if os.name != "nt":
        fail("Startup Apps Manager reads the Windows registry; it works on Windows only.")
    import winreg
    return winreg


def _folders():
    return {"folder:user": os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"),
            "folder:common": os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"),
                                          r"Microsoft\Windows\Start Menu\Programs\StartUp")}


class WindowsTools:
    env = dict(os.environ)
    offset = None

    @staticmethod
    def _root(hive):
        wr = _winreg()
        return wr.HKEY_CURRENT_USER if hive == "HKCU" else wr.HKEY_LOCAL_MACHINE

    @staticmethod
    def _values(hive, key):
        wr = _winreg()
        out = {}
        try:
            with wr.OpenKey(WindowsTools._root(hive), key, 0, wr.KEY_READ | wr.KEY_WOW64_64KEY) as k:
                i = 0
                while True:
                    try:
                        name, data, kind = wr.EnumValue(k, i)
                    except OSError:
                        break
                    out[name] = (data, kind)
                    i += 1
        except FileNotFoundError:
            pass
        except PermissionError:
            fail(f"Windows did not allow reading {hive}\\{key}.")
        return out

    @staticmethod
    def entries():
        wr = _winreg()
        found = []
        folders = _folders()
        for where, hive, source, approved in core.LOCATIONS:
            states = WindowsTools._values(hive, core.APPROVED + "\\" + approved)
            if source.startswith("folder:"):
                folder = folders[source]
                try:
                    names = [n for n in os.listdir(folder) if n.lower() != "desktop.ini"
                             and os.path.isfile(os.path.join(folder, n))]
                except OSError:
                    names = []
                for n in names:
                    st = states.get(n, (None, None))[0]
                    found.append(core.Entry(where, hive, source, approved, n, os.path.join(folder, n),
                                            st if isinstance(st, bytes) else None))
                continue
            for name, (data, kind) in WindowsTools._values(hive, source).items():
                if kind not in (wr.REG_SZ, wr.REG_EXPAND_SZ) or not name:
                    continue
                st = states.get(name, (None, None))[0]
                found.append(core.Entry(where, hive, source, approved, name, str(data),
                                        st if isinstance(st, bytes) else None))
        return found

    @staticmethod
    def write(hive, key, name, data):
        wr = _winreg()
        try:
            with wr.CreateKeyEx(WindowsTools._root(hive), key, 0, wr.KEY_SET_VALUE | wr.KEY_WOW64_64KEY) as k:
                wr.SetValueEx(k, name, 0, wr.REG_BINARY, data)
        except PermissionError:
            fail("Windows refused the change: items for all users need administrator rights. Close the app, "
                 "right-click it, choose 'Run as administrator' and try again.")
        except OSError as e:
            fail(f"Windows could not save the change ({e}).")

    @staticmethod
    def exists(path):
        return os.path.exists(path) if os.path.isabs(path) else False


WindowsTools.offset = datetime.now().astimezone().tzinfo


def confirm(v: dict):
    if v.get("action") == core.LIST or v.get("dry_run"):
        return None
    e = core.pick(WindowsTools.entries(), v.get("item"))
    enable = v.get("action") == core.ENABLE
    if e.enabled == enable:
        return None
    return core.describe(e, enable)


def compute(v: dict):
    return core.run(v, WindowsTools, datetime.now(timezone.utc))


SPEC = {
    "slug": "startup-apps-manager",
    "name": "Startup Apps Manager",
    "tagline": "Enable or disable startup programs",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("item", "Startup item", help="Its number in the list or its exact name, e.g. 3 or OneDrive"),
        Input("show", "List: show", "select", value=core.SHOW_ALL, options=core.SHOWS),
        Input("dry_run", "Only show what would change", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
