"""Service Manager — list Windows services, start, stop or restart one, and change how it starts."""
import base64
import os
import subprocess
import time

import core
from smallapps_win.spec import Input, fail

LIST_SCRIPT = ("[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'; "
               "$s = Get-CimInstance Win32_Service | Select-Object Name,DisplayName,State,StartMode,DelayedAutoStart,"
               "ProcessId; ConvertTo-Json -InputObject @($s) -Compress")


def _run(args, timeout=60):
    if os.name != "nt":
        fail("Service Manager controls Windows services; it works on Windows only.")
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        fail(f"{args[0]} did not answer within {timeout} seconds. Try again.")
    except OSError as e:
        fail(f"{args[0]} could not run ({e}).")
    return done.returncode, _decode(done.stdout) + _decode(done.stderr)


def _decode(raw):
    raw = raw or b""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("oem" if os.name == "nt" else "cp437", errors="replace")


class WindowsTools:
    @staticmethod
    def list_json():
        script = base64.b64encode(LIST_SCRIPT.encode("utf-16-le")).decode("ascii")
        if os.name != "nt":
            fail("Service Manager controls Windows services; it works on Windows only.")
        try:
            done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", script],
                                  capture_output=True, timeout=90,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            fail("Windows PowerShell did not list the services within 90 seconds. Try again.")
        except OSError as e:
            fail(f"Windows PowerShell could not run ({e}).")
        if done.returncode != 0:
            fail("Windows PowerShell could not list the services. Try again.")
        return (done.stdout or b"").decode("utf-8", errors="replace")

    @staticmethod
    def sc(args):
        return _run(args, timeout=30)

    @staticmethod
    def wait(seconds):
        time.sleep(seconds)


def confirm(v: dict):
    if v.get("action") not in core.CHANGES or v.get("dry_run"):
        return None
    start_type = v.get("start_type") if v.get("action") == core.SET else None
    key, display = core.resolve(WindowsTools, v.get("service"))
    core.check_allowed(v["action"], key, start_type)
    return core.describe(v["action"], key, display, start_type)


def compute(v: dict):
    return core.run(v, WindowsTools)


SPEC = {
    "slug": "service-manager",
    "name": "Service Manager",
    "tagline": "Start and stop services",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("service", "Service", help="Its Name (e.g. Spooler) or exact display name (e.g. Print Spooler)"),
        Input("start_type", "Start type (for 'Set start type')", "select", value="Manual",
              options=list(core.START_TYPES)),
        Input("show", "List: which services", "select", value=core.SHOW_ALL, options=core.SHOWS),
        Input("search", "List: only names containing", help="e.g. sql, print, update"),
        Input("dry_run", "Only show what would be done", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
