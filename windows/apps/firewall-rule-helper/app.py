"""Firewall Rule Helper — block a program from the internet and network with Windows Defender Firewall."""
import base64
import os
import subprocess
from datetime import date

import core
from smallapps_win.spec import Input, fail

UTF8 = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'; "
STATE_SCRIPT = UTF8 + f"""
$r = Get-NetFirewallRule -Group {core.ps_quote(core.GROUP)} -ErrorAction SilentlyContinue | ForEach-Object {{
  $f = $_ | Get-NetFirewallApplicationFilter
  [pscustomobject]@{{ Name = $_.Name; DisplayName = $_.DisplayName; Direction = [string]$_.Direction;
                     Action = [string]$_.Action; Enabled = [string]$_.Enabled; Program = $f.Program }}
}}
$p = Get-NetFirewallProfile | ForEach-Object {{ [pscustomobject]@{{ Profile = $_.Name; Enabled = [string]$_.Enabled }} }}
ConvertTo-Json -InputObject @{{ Rules = @($r); Profiles = @($p) }} -Depth 4 -Compress
"""


def _powershell(script, timeout=90):
    if os.name != "nt":
        fail("Firewall Rule Helper changes Windows Defender Firewall; it works on Windows only.")
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                              capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        fail(f"Windows PowerShell did not answer within {timeout} seconds. Try again.")
    except OSError as e:
        fail(f"Windows PowerShell could not run ({e}).")
    out = (done.stdout or b"").decode("utf-8", errors="replace")
    err = (done.stderr or b"").decode("utf-8", errors="replace")
    return done.returncode, out + ("\n" + err if done.returncode else "")


class WindowsTools:
    @staticmethod
    def state_json():
        code, out = _powershell(STATE_SCRIPT)
        if code != 0:
            fail("Windows PowerShell could not read the firewall rules.")
        return out

    @staticmethod
    def powershell(script):
        return _powershell(UTF8 + script)

    @staticmethod
    def exists(path):
        return os.path.isfile(path)


def confirm(v: dict):
    if v.get("action") == core.LIST or v.get("dry_run"):
        return None
    rules = core.parse_state(WindowsTools.state_json())[0] if v.get("action") == core.UNBLOCK else []
    return core.describe(v, rules, WindowsTools.exists) or None


def compute(v: dict):
    return core.run(v, WindowsTools, date.today().isoformat())


SPEC = {
    "slug": "firewall-rule-helper",
    "name": "Firewall Rule Helper",
    "tagline": "Block an app with one click",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.BLOCK, options=core.ACTIONS),
        Input("program", "Program (.exe)", "file", filetypes=[("Programs", "*.exe"), ("All files", "*.*")],
              help="Browse to the app's .exe, e.g. C:\\Program Files\\Game\\game.exe"),
        Input("direction", "Block", "select", value=core.BOTH, options=list(core.DIRECTIONS)),
        Input("dry_run", "Only show what would be done", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
