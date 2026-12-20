"""Internet Usage Monitor — data downloaded and uploaded per day, and what is left of a monthly bundle."""
import base64
import json
import os
import subprocess
import time
from datetime import datetime

import core
from smallapps_win.spec import Input, fail

SCRIPT = ("[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'; "
          r"""$p = @(Get-NetAdapter -Physical -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
$s = @(Get-NetAdapterStatistics -ErrorAction SilentlyContinue | Where-Object { $p -contains $_.Name } |
  ForEach-Object { [pscustomobject]@{ Name = $_.Name; ReceivedBytes = [int64]$_.ReceivedBytes; SentBytes = [int64]$_.SentBytes } })
$b = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
ConvertTo-Json -InputObject ([pscustomobject]@{ boot = $b; stats = $s }) -Compress -Depth 4""")


class WindowsTools:
    _boot = ""

    @staticmethod
    def stats_json():
        if os.name != "nt":
            fail("Internet Usage Monitor reads Windows' network counters; it works on Windows only.")
        enc = base64.b64encode(SCRIPT.encode("utf-16-le")).decode("ascii")
        try:
            done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                                  capture_output=True, timeout=60,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except FileNotFoundError:
            fail("Windows PowerShell was not found on this PC.")
        except subprocess.TimeoutExpired:
            fail("Windows did not report the network counters within 60 seconds. Try again.")
        except OSError as e:
            fail(f"Windows PowerShell could not run ({e}).")
        try:
            data = json.loads((done.stdout or b"").decode("utf-8", errors="replace").strip() or "{}")
        except json.JSONDecodeError:
            fail("Windows gave unreadable network counters. Try again.")
        WindowsTools._boot = str(data.get("boot") or "") if isinstance(data, dict) else ""
        return json.dumps(data.get("stats") if isinstance(data, dict) else [])

    @staticmethod
    def boot_time():
        return WindowsTools._boot

    @staticmethod
    def now():
        return datetime.now().replace(microsecond=0)

    @staticmethod
    def wait(seconds):
        time.sleep(seconds)


def confirm(v: dict):
    return core.describe(v)


def compute(v: dict):
    return core.run(v, WindowsTools)


SPEC = {
    "slug": "internet-usage-monitor",
    "name": "Internet Usage Monitor",
    "tagline": "Data used per day",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.NOW, options=core.ACTIONS),
        Input("log", "Usage log (.csv)", "file", new_ok=True, filetypes=[("CSV log", "*.csv")],
              help="Pick your log, or type a new name to start a new log"),
        Input("every", "Keep recording: a reading every (minutes)", "number", value="5", help="1 to 60"),
        Input("hours", "Keep recording: for (hours)", "number", value="8", help="Up to 24; close the app to stop early"),
        Input("limit", "Monthly data limit (GB)", "number", value="0",
              help="Your bundle's size, e.g. 50; 0 = no limit"),
        Input("start_day", "Bundle renews on day", "number", value="1", help="Day of the month, 1 to 28"),
        Input("only", "Count only adapters whose name contains", help="e.g. Wi-Fi; empty = all"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
