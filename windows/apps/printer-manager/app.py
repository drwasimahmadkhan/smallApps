"""Printer Manager — see the default printer, every printer's state and queue; change the default."""
import base64
import os
import subprocess
from datetime import datetime, timezone

import core
from smallapps_win.spec import Input, fail

PRE = ("[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'; "
       "$ErrorActionPreference = 'Stop'; ")
LIST_SCRIPT = PRE + r"""
$p = @(Get-CimInstance Win32_Printer | Select-Object Name,Default,WorkOffline,PrinterStatus,DetectedErrorState,
  PortName,DriverName,Shared,Network)
$j = @(Get-CimInstance Win32_PrintJob | ForEach-Object { [pscustomobject]@{ Name = $_.Name; Document = $_.Document;
  TotalPages = [int]$_.TotalPages; Size = [int64]$_.Size;
  TimeSubmitted = $(if ($_.TimeSubmitted) { $_.TimeSubmitted.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') } else { '' }) } })
ConvertTo-Json -InputObject ([pscustomobject]@{ printers = $p; jobs = $j }) -Compress -Depth 4
"""
# The printer's name reaches PowerShell as an environment variable, never inside the script text.
METHOD_SCRIPT = PRE + r"""
$p = @(Get-CimInstance Win32_Printer | Where-Object { $_.Name -eq $env:SMALLAPPS_PRINTER })
if ($p.Count -ne 1) { exit 1801 }
$r = Invoke-CimMethod -InputObject $p[0] -MethodName $env:SMALLAPPS_METHOD
exit [int]$r.ReturnValue
"""
WINDOWS_KEY = r"Software\Microsoft\Windows NT\CurrentVersion\Windows"


def _need_windows():
    if os.name != "nt":
        fail("Printer Manager works with Windows' printers; it works on Windows only.")


def powershell(script, env=None, timeout=90):
    _need_windows()
    enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    full_env = dict(os.environ, **(env or {}))
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                              capture_output=True, timeout=timeout, env=full_env,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        fail("Windows PowerShell was not found on this PC.")
    except subprocess.TimeoutExpired:
        fail(f"Windows did not answer within {timeout} seconds. Try again.")
    except OSError as e:
        fail(f"Windows PowerShell could not run ({e}).")
    return done.returncode, (done.stdout or b"").decode("utf-8", errors="replace")


class WindowsTools:
    @staticmethod
    def list_json():
        code, out = powershell(LIST_SCRIPT)
        if code != 0:
            fail("Windows could not list the printers. Check that the Print Spooler service is running "
                 "(Service Manager can start it) and try again.")
        return out

    @staticmethod
    def windows_manages():
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WINDOWS_KEY) as k:
                value, _ = winreg.QueryValueEx(k, "LegacyDefaultPrinterMode")
        except FileNotFoundError:
            return True       # not set: Windows 10/11 manage the default
        except OSError:
            return None
        return value != 1

    @staticmethod
    def stop_windows_managing():
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WINDOWS_KEY, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "LegacyDefaultPrinterMode", 0, winreg.REG_DWORD, 1)
        except OSError as e:
            fail(f"Windows did not let the app change 'Let Windows manage my default printer' ({e}). "
                 "Turn it off in Settings > Bluetooth & devices > Printers & scanners.")

    @staticmethod
    def _method(name, method):
        code, _ = powershell(METHOD_SCRIPT, {"SMALLAPPS_PRINTER": name, "SMALLAPPS_METHOD": method})
        return code

    @staticmethod
    def set_default(name):
        return WindowsTools._method(name, "SetDefaultPrinter")

    @staticmethod
    def test_page(name):
        return WindowsTools._method(name, "PrintTestPage")

    @staticmethod
    def open_queue(name):
        _need_windows()
        try:
            subprocess.Popen(["rundll32.exe", "printui.dll,PrintUIEntry", "/o", "/n", name])
        except OSError as e:
            fail(f"Windows could not open the queue window ({e}).")


def confirm(v: dict):
    if v.get("action") not in (core.DEFAULT, core.TEST):
        return None
    p = core.pick(core.parse(WindowsTools.list_json()), v.get("printer"))
    return core.describe(v["action"], p, bool(v.get("stop_auto")), bool(WindowsTools.windows_manages()))


def compute(v: dict):
    return core.run(v, WindowsTools, datetime.now(timezone.utc))


SPEC = {
    "slug": "printer-manager",
    "name": "Printer Manager",
    "tagline": "Default printer and queue",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("printer", "Printer", help="Its number in the list or its name, e.g. 2 or LaserJet"),
        Input("stop_auto", "When making a default: stop Windows from changing it back", "check", value=True,
              help="Turns off 'Let Windows manage my default printer' for your account"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
