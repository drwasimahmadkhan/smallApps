"""Restore Point Creator — list this PC's System Restore points and make a new one, after asking."""
import os
import subprocess
from datetime import datetime

import core
from smallapps_win.spec import Input, fail

REG_KEY = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore"
POLICY_KEY = r"SOFTWARE\Policies\Microsoft\Windows NT\SystemRestore"


def _windows_only():
    if os.name != "nt":
        fail("Restore Point Creator works with Windows System Restore; it runs on Windows only.")


def _exe():
    """64-bit Windows PowerShell even from a 32-bit Python (Checkpoint-Computer needs the native one)."""
    root = os.environ.get("SystemRoot", r"C:\Windows")
    for sub in ("Sysnative", "System32"):
        p = os.path.join(root, sub, "WindowsPowerShell", "v1.0", "powershell.exe")
        if os.path.exists(p):
            return p
    return "powershell.exe"


def _run(args, timeout):
    _windows_only()
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        fail(f"Windows PowerShell did not finish within {timeout} seconds. Try again.")
    except OSError as e:
        fail(f"Windows PowerShell could not run ({e}).")
    out = (done.stdout or b"").decode("utf-8", errors="replace")
    err = (done.stderr or b"").decode("utf-8", errors="replace")
    return done.returncode, (out + "\n" + err).strip() if done.returncode else out


def _reg(key, name):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


class WindowsTools:
    @staticmethod
    def status():
        _windows_only()
        import ctypes
        try:
            admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
        except (AttributeError, OSError):
            admin = False
        return core.make_status(admin, _reg(REG_KEY, "RPSessionInterval"),
                                _reg(REG_KEY, "SystemRestorePointCreationFrequency"), _reg(POLICY_KEY, "DisableSR"))

    @staticmethod
    def list_json():
        return _run(core.powershell_args(core.LIST_SCRIPT, _exe()), 120)

    @staticmethod
    def powershell(args):
        args = [_exe()] + list(args[1:])
        return _run(args, 600)


def _clock():
    now = datetime.now().astimezone()
    return now, now.utcoffset()


def confirm(v: dict):
    if v.get("action") != core.CREATE or v.get("dry_run"):
        return None
    description = core.check_description(v.get("description"))
    kind = core.point_type(v.get("point_type"))
    status = WindowsTools.status()
    if core.blockers(status):
        return None          # nothing will run; the result explains why
    now, offset = _clock()
    code, listed = WindowsTools.list_json()
    try:
        points = core.parse_points(listed) if code == 0 else []
    except Exception:  # noqa: BLE001
        points = []
    return core.describe(description, kind, core.create_script(description, kind),
                         core.skip_reason(points, status, now, offset))


def compute(v: dict):
    now, offset = _clock()
    return core.run(v, WindowsTools, now, offset)


SPEC = {
    "slug": "restore-point-creator",
    "name": "Restore Point Creator",
    "tagline": "Make and list System Restore points",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("description", "Description of the new point", value="Before installing new software",
              help="Up to 200 characters; shown later in System Restore"),
        Input("point_type", "What it is for", "select", value=core.TYPE_LABELS[0], options=core.TYPE_LABELS),
        Input("dry_run", "Only show what would be run", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
