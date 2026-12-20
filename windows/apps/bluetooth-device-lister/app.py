"""Bluetooth Device Lister — the Bluetooth devices paired with this PC, one row each, with status and address."""
import base64
import os
import subprocess

import core
from smallapps_win.spec import Input, fail

SCRIPT = ("[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'; "
          r"""$d = @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object {
  $_.InstanceId -match '^(BTHENUM|BTHLE|BTHLEDEVICE|BTHHFENUM|BTHMODEM)\\' -or $_.Class -eq 'Bluetooth' } |
  Select-Object FriendlyName,Class,Status,Present,InstanceId)
ConvertTo-Json -InputObject $d -Compress""")
DEVICES_KEY = r"SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices"


def pnp_json():
    if os.name != "nt":
        fail("Bluetooth Device Lister reads Windows' device list; it works on Windows only.")
    enc = base64.b64encode(SCRIPT.encode("utf-16-le")).decode("ascii")
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                              capture_output=True, timeout=90,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        fail("Windows PowerShell was not found on this PC.")
    except subprocess.TimeoutExpired:
        fail("Windows took longer than 90 seconds to list the devices. Try again.")
    except OSError as e:
        fail(f"Windows PowerShell could not run ({e}).")
    if done.returncode != 0:
        fail("Windows could not list the devices. Try again.")
    return (done.stdout or b"").decode("utf-8", errors="replace")


def registry():
    """{address: {value name: data}} from BTHPORT's device records (read-only; missing keys are fine)."""
    import winreg as wr

    out = {}
    try:
        root = wr.OpenKey(wr.HKEY_LOCAL_MACHINE, DEVICES_KEY, 0, wr.KEY_READ | wr.KEY_WOW64_64KEY)
    except OSError:
        return out
    with root:
        i = 0
        while True:
            try:
                sub = wr.EnumKey(root, i)
            except OSError:
                break
            i += 1
            vals = {}
            try:
                with wr.OpenKey(root, sub) as k:
                    for name in ("Name", "LastConnected", "LastSeen"):
                        try:
                            vals[name] = wr.QueryValueEx(k, name)[0]
                        except OSError:
                            pass
            except OSError:
                continue
            out[sub] = vals
    return out


def compute(v: dict):
    return core.run(v, pnp_json(), registry(), lambda d: d.astimezone())


SPEC = {
    "slug": "bluetooth-device-lister",
    "name": "Bluetooth Device Lister",
    "tagline": "Paired devices list",
    "button": "List devices",
    "inputs": [
        Input("show", "Show", "select", value=core.ALL, options=core.SHOWS),
        Input("search", "Only names or addresses containing", help="e.g. airdopes, JBL, 00:1A"),
        Input("details", "Show every Windows entry of each device (for troubleshooting)", "check", value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
