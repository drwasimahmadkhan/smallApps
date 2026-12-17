"""Windows Update History — the updates Windows installed or failed to install, newest first."""
import base64
import os
import subprocess
from datetime import datetime, timezone

import core
from smallapps_win.spec import Input, fail

PRE = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'; "
HISTORY_SCRIPT = PRE + r"""
$ErrorActionPreference = 'Stop'
try {
  $searcher = (New-Object -ComObject Microsoft.Update.Session).CreateUpdateSearcher()
  $n = $searcher.GetTotalHistoryCount()
  $rows = @()
  if ($n -gt 0) {
    $rows = @($searcher.QueryHistory(0, [Math]::Min($n, 5000)) | ForEach-Object {
      [pscustomobject]@{ Date = $_.Date.ToString('yyyy-MM-ddTHH:mm:ssZ'); Title = $_.Title;
        Operation = [int]$_.Operation; ResultCode = [int]$_.ResultCode; HResult = [int64]$_.HResult } })
  }
  ConvertTo-Json -InputObject @($rows) -Compress
} catch { [Console]::Error.WriteLine($_.Exception.Message); exit 3 }
"""
HOTFIX_SCRIPT = PRE + r"""
$rows = @(Get-HotFix | ForEach-Object {
  [pscustomobject]@{ HotFixID = $_.HotFixID; Description = $_.Description;
    InstalledOn = $(if ($_.InstalledOn) { $_.InstalledOn.ToString('yyyy-MM-dd') } else { '' }) } })
ConvertTo-Json -InputObject @($rows) -Compress
"""


def fetch(source):
    if os.name != "nt":
        fail("Windows Update History reads Windows' own update records; it works on Windows only.")
    script = HISTORY_SCRIPT if source == core.HISTORY else HOTFIX_SCRIPT
    enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                              capture_output=True, timeout=180,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        fail("Windows PowerShell was not found on this PC.")
    except subprocess.TimeoutExpired:
        fail("Windows took longer than 3 minutes to list the updates. Try again.")
    except OSError as e:
        fail(f"Windows PowerShell could not run ({e}).")
    if done.returncode != 0:
        err = " ".join((done.stderr or b"").decode("utf-8", errors="replace").split())[:200]
        fail("Windows could not read the update history" + (f" ({err})" if err else "") +
             ". Try 'Installed hotfixes' instead, or try again after a restart.")
    return (done.stdout or b"").decode("utf-8", errors="replace")


def compute(v: dict):
    return core.run(v, fetch, datetime.now(timezone.utc), lambda d: d.astimezone())


SPEC = {
    "slug": "windows-update-history",
    "name": "Windows Update History",
    "tagline": "Recent updates list",
    "button": "Show updates",
    "inputs": [
        Input("source", "Read from", "select", value=core.HISTORY, options=core.SOURCES),
        Input("show", "Show", "select", value=core.NO_DEFS, options=core.SHOWS),
        Input("days", "Show the last (days)", "number", value="90", help="1 to 3650"),
        Input("search", "Only titles containing", help="e.g. KB5046617, .NET, Intel"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
