"""DNS Changer — switch a network adapter's DNS servers to a well-known service, your own, or automatic."""
import base64
import os
import subprocess

import core
from smallapps_win.spec import Input, fail

UTF8 = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'; "
LIST_SCRIPT = UTF8 + r"""
$a = Get-NetAdapter | Where-Object { $_.Status -ne 'Not Present' } | ForEach-Object {
  $i = $_.ifIndex
  $v4 = (Get-DnsClientServerAddress -InterfaceIndex $i -AddressFamily IPv4 -ErrorAction SilentlyContinue).ServerAddresses
  $v6 = (Get-DnsClientServerAddress -InterfaceIndex $i -AddressFamily IPv6 -ErrorAction SilentlyContinue).ServerAddresses
  $reg = Get-ItemProperty -Path ("HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces\" + $_.InterfaceGuid) -ErrorAction SilentlyContinue
  [pscustomobject]@{ Name = $_.Name; Index = [int]$i; Status = [string]$_.Status; Description = $_.InterfaceDescription;
                     IPv4 = @($v4); IPv6 = @($v6); Static = [string]$reg.NameServer }
}
ConvertTo-Json -InputObject @($a) -Depth 3 -Compress
"""


def _powershell(script, timeout=90):
    if os.name != "nt":
        fail("DNS Changer changes Windows network settings; it works on Windows only.")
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
    def adapters_json():
        code, out = _powershell(LIST_SCRIPT)
        if code != 0:
            fail("Windows PowerShell could not list the network adapters.")
        return out

    @staticmethod
    def powershell(script):
        return _powershell(UTF8 + script)


def confirm(v: dict):
    if v.get("action") != core.SWITCH or v.get("dry_run"):
        return None
    label, v4, v6 = core.target(v)
    a = core.pick(core.parse_adapters(WindowsTools.adapters_json()), v.get("adapter"))
    return core.describe(a, label, v4, v6)


def compute(v: dict):
    return core.run(v, WindowsTools)


SPEC = {
    "slug": "dns-changer",
    "name": "DNS Changer",
    "tagline": "Switch DNS servers quickly",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.SHOW, options=core.ACTIONS),
        Input("adapter", "Network adapter", value="Wi-Fi", help="Its number in the list or its name, e.g. Wi-Fi or Ethernet"),
        Input("preset", "DNS to use", "select", value="Cloudflare", options=core.CHOICES),
        Input("custom", "Custom DNS servers", help="Only for 'Custom': e.g. 192.168.1.1 or 1.1.1.1, 8.8.8.8"),
        Input("ipv6", "Also set IPv6 DNS (for the services in the list)", "check", value=True),
        Input("dry_run", "Only show what would be done", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
