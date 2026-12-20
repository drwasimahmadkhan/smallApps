"""Installed Apps Lister — every installed program (as in Apps & features) in a table and a CSV file."""
import os
import subprocess

import core
from smallapps_win.spec import Input, fail

UNINSTALL = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
FIELDS = ("DisplayName", "DisplayVersion", "Publisher", "InstallDate", "EstimatedSize", "SystemComponent",
          "ParentKeyName", "ReleaseType", "UninstallString", "QuietUninstallString")


def read_registry() -> list:
    """Raw Uninstall entries from the 64-bit and 32-bit all-users lists and the current user's list."""
    import winreg as w
    places = [(w.HKEY_LOCAL_MACHINE, w.KEY_WOW64_64KEY, "All users"),
              (w.HKEY_LOCAL_MACHINE, w.KEY_WOW64_32KEY, "All users"),
              (w.HKEY_CURRENT_USER, 0, "Current user")]
    out = []
    for hive, view, scope in places:
        try:
            root = w.OpenKey(hive, UNINSTALL, 0, w.KEY_READ | view)
        except OSError:
            continue
        with root:
            i = 0
            while True:
                try:
                    name = w.EnumKey(root, i)
                except OSError:
                    break
                i += 1
                entry = {"scope": scope, "key": name}
                try:
                    with w.OpenKey(root, name, 0, w.KEY_READ | view) as k:
                        for f in FIELDS:
                            try:
                                entry[f] = w.QueryValueEx(k, f)[0]
                            except OSError:
                                pass
                except OSError:
                    continue
                out.append(entry)
    return out


def store_apps() -> str:
    try:
        done = subprocess.run(core.powershell_args(core.STORE_SCRIPT), capture_output=True, timeout=120,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        fail(f"PowerShell could not list the Microsoft Store apps ({e}). Untick that option and try again.")
    return (done.stdout or b"").decode("utf-8", errors="replace")


def compute(v: dict):
    if os.name != "nt":
        fail("Installed programs are listed in the Windows registry; this app works on Windows only.")
    return core.build(read_registry(), store_apps() if v.get("store") else None, v)


SPEC = {
    "slug": "installed-apps-lister",
    "name": "Installed Apps Lister",
    "tagline": "List installed programs to CSV",
    "button": "List programs",
    "inputs": [
        Input("search", "Search (name or publisher)", help="Leave empty to list everything"),
        Input("sort", "Sort by", "select", value=core.BY_NAME, options=core.SORTS),
        Input("store", "Also list Microsoft Store apps (e.g. WhatsApp from the Store)", "check", value=False),
        Input("updates", "Include Windows updates and hidden system components", "check", value=False),
        Input("csv", "Save the list as CSV (optional)", "savefile", filetypes=[("CSV", "*.csv")],
              help="A new file is always made; an existing file is never replaced"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
