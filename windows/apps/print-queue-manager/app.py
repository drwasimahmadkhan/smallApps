"""Print Queue Manager — see every waiting print job, cancel stuck ones, or reset the print spooler."""
import base64
import json
import os
import subprocess
import time
from datetime import datetime, timezone

import core
from smallapps_win.spec import Input, fail

PRE = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'; "
JOBS_SCRIPT = PRE + r"""
$j = @(Get-CimInstance Win32_PrintJob -ErrorAction Stop | ForEach-Object { [pscustomobject]@{ Name = $_.Name;
  Document = $_.Document; Owner = $_.Owner; TotalPages = [int]$_.TotalPages; PagesPrinted = [int]$_.PagesPrinted;
  Size = [int64]$_.Size; StatusMask = [int]$_.StatusMask;
  TimeSubmitted = $(if ($_.TimeSubmitted) { $_.TimeSubmitted.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') } else { '' }) } })
ConvertTo-Json -InputObject @($j) -Compress
"""
# The job names reach PowerShell in an environment variable, one per line, never inside the script text.
CANCEL_SCRIPT = PRE + r"""
$all = @(Get-CimInstance Win32_PrintJob)
$res = @(foreach ($n in ($env:SMALLAPPS_JOBS -split "`n")) {
  if (-not $n) { continue }
  $j = @($all | Where-Object { $_.Name -eq $n })
  if ($j.Count -eq 0) { [pscustomobject]@{ Name = $n; Error = 'already gone' }; continue }
  try { $j | Remove-CimInstance -ErrorAction Stop; [pscustomobject]@{ Name = $n; Error = '' } }
  catch { [pscustomobject]@{ Name = $n; Error = $_.Exception.Message } }
})
ConvertTo-Json -InputObject $res -Compress
"""


def _need_windows():
    if os.name != "nt":
        fail("Print Queue Manager works with Windows' print queues; it works on Windows only.")


def _run(args, timeout, env=None):
    _need_windows()
    try:
        return subprocess.run(args, capture_output=True, timeout=timeout, env=env,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        fail(f"{args[0]} was not found on this PC.")
    except subprocess.TimeoutExpired:
        fail(f"Windows did not answer within {timeout} seconds. Try again.")
    except OSError as e:
        fail(f"{args[0]} could not run ({e}).")


def powershell(script, env=None):
    enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    done = _run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc], 90,
                dict(os.environ, **(env or {})))
    return done.returncode, (done.stdout or b"").decode("utf-8", errors="replace")


def spool_folder():
    return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "spool", "PRINTERS")


class WindowsTools:
    @staticmethod
    def jobs_json():
        code, out = powershell(JOBS_SCRIPT)
        if code != 0:
            fail("Windows could not list the print jobs. If the Print Spooler service is stopped, use "
                 "'Reset the print spooler' or start it in Service Manager.")
        return out

    @staticmethod
    def cancel(names):
        code, out = powershell(CANCEL_SCRIPT, {"SMALLAPPS_JOBS": "\n".join(names)})
        try:
            data = json.loads(out.strip() or "[]")
        except json.JSONDecodeError:
            fail("Windows gave an unreadable answer while cancelling. List the jobs again to see what is left.")
        data = [data] if isinstance(data, dict) else data
        return {str(d.get("Name")): str(d.get("Error") or "") for d in data if isinstance(d, dict)}

    @staticmethod
    def spool_files():
        _need_windows()
        try:
            return [e.name for e in os.scandir(spool_folder()) if e.is_file(follow_symlinks=False)]
        except PermissionError:
            fail("Windows did not let the app read the spool folder. Run the app as administrator.")
        except OSError as e:
            fail(f"The spool folder could not be read ({e.strerror or e}).")

    @staticmethod
    def delete_spool(name):
        try:
            os.remove(os.path.join(spool_folder(), name))
            return ""
        except FileNotFoundError:
            return ""
        except OSError as e:
            return e.strerror or str(e)

    @staticmethod
    def sc(args):
        done = _run(args, 30)
        out = (done.stdout or b"") + (done.stderr or b"")
        return done.returncode, out.decode("utf-8", errors="replace")

    @staticmethod
    def wait(seconds):
        time.sleep(seconds)

    @staticmethod
    def is_admin():
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except (AttributeError, OSError):
            return False


def confirm(v: dict):
    if v.get("action") in (None, core.LIST) or v.get("dry_run"):
        return None
    jobs = core.parse_jobs(WindowsTools.jobs_json())
    core.stuck_minutes(v)
    return core.describe(v, jobs, datetime.now(timezone.utc))


def compute(v: dict):
    return core.run(v, WindowsTools, datetime.now(timezone.utc))


SPEC = {
    "slug": "print-queue-manager",
    "name": "Print Queue Manager",
    "tagline": "View and clear stuck print jobs",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("printer", "Printer", help="For 'all jobs on a printer' (or when two printers have the same job ID)"),
        Input("job", "Job ID", help="For 'Cancel one job': the number in the Job ID column"),
        Input("minutes", "Call a job stuck after (minutes)", "number", value="30", help="1 to 10080"),
        Input("dry_run", "Only show what would be done", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
