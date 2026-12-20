"""Login Event Viewer — recent sign-ins, failed sign-in attempts and sign-outs on this PC."""
import base64
import json
import os
import subprocess
from datetime import datetime

import core
from smallapps_win.spec import Input, fail, number


def _run(args, timeout=90):
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        fail("Reading the event log took too long. Try fewer days.")
    except OSError as e:
        fail(f"{args[0]} could not run ({e}).")
    raw = done.stdout or b""
    try:
        return done.returncode, raw.decode("utf-8")
    except UnicodeDecodeError:
        return done.returncode, raw.decode("oem", errors="replace")


def _query(log, q):
    return _run(["wevtutil", "qe", log, "/q:" + q, "/f:xml", "/e:Events", "/rd:true", f"/c:{core.MAX_EVENTS}"])


def _names(sids):
    """Account names for SIDs, from Windows (each SID was checked to be S-1-digits before it is used here)."""
    if not sids:
        return {}
    listed = ",".join("'" + s + "'" for s in sids)
    script = ("[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $n = @{}; foreach ($s in @(" + listed + ")) "
              "{ try { $n[$s] = (New-Object System.Security.Principal.SecurityIdentifier($s)).Translate("
              "[System.Security.Principal.NTAccount]).Value } catch {} }; $n | ConvertTo-Json -Compress")
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    code, out = _run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded], timeout=60)
    try:
        data = json.loads(out) if code == 0 and out.strip() else {}
    except json.JSONDecodeError:
        data = {}
    return {k: str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def compute(v: dict):
    if os.name != "nt":
        fail("Login Event Viewer reads the Windows event log; it works on Windows only.")
    days = int(number(v.get("days"), "Days back", integer=True, minimum=1, maximum=core.MAX_DAYS))
    now = datetime.now().astimezone()
    code, security = _query("Security", core.security_query(days))
    if code == 0:
        return core.run(v, now, now.tzinfo, security)
    code, winlogon = _query("System", core.winlogon_query(days))
    if code != 0:
        fail("Windows did not let this app read the event log.")
    return core.run(v, now, now.tzinfo, None, winlogon, _names(core.sids(winlogon)))


SPEC = {
    "slug": "login-event-viewer",
    "name": "Login Event Viewer",
    "tagline": "Recent sign-ins on this PC",
    "button": "Show sign-ins",
    "inputs": [
        Input("show", "Show", "select", value=core.PEOPLE, options=core.SHOWS),
        Input("days", "Days back", "number", value="7", help="1 to 90"),
        Input("account", "Only this account (optional)", help="Part of the user name, e.g. ali"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
