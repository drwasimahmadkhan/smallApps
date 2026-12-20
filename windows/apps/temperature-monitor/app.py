"""Temperature Monitor — show the temperatures Windows reports (ACPI thermal zones), over a few readings."""
import base64
import os
import subprocess

import core
from smallapps_win.spec import Input, fail

SCRIPT = r"""[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'
$res = @()
for ($i = 0; $i -lt {N}; $i++) {
  $err = $null
  $a = @(Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction SilentlyContinue -ErrorVariable err |
         Select-Object InstanceName, CurrentTemperature, CriticalTripPoint, PassiveTripPoint)
  $p = @(Get-CimInstance -ClassName Win32_PerfFormattedData_Counters_ThermalZoneInformation -ErrorAction SilentlyContinue |
         Select-Object Name, Temperature, HighPrecisionTemperature)
  $res += [pscustomobject]@{ Acpi = $a; Perf = $p; AcpiError = [string]($err | Select-Object -First 1) }
  if ($i -lt {N} - 1) { Start-Sleep -Seconds {S} }
}
ConvertTo-Json -InputObject @($res) -Depth 4 -Compress
"""


def read_windows(n: int, every: int) -> str:
    """Take n readings, `every` seconds apart, in one PowerShell run (n and every are checked whole numbers)."""
    if os.name != "nt":
        fail("Temperature Monitor reads Windows' temperature sensors; it works on Windows only.")
    script = SCRIPT.replace("{N}", str(int(n))).replace("{S}", str(int(every)))
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    timeout = (n - 1) * every + 90
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                              capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        fail(f"Windows did not give the readings within {timeout} seconds. Try fewer readings.")
    except OSError as e:
        fail(f"Windows PowerShell could not run ({e}).")
    return (done.stdout or b"").decode("utf-8", errors="replace")


def compute(v: dict, reader=read_windows):
    s = core.settings(v)
    return core.report(reader(s["readings"], s["every"]), s)


SPEC = {
    "slug": "temperature-monitor",
    "name": "Temperature Monitor",
    "tagline": "CPU temperature display",
    "button": "Read temperatures",
    "inputs": [
        Input("readings", "Number of readings", value="5", help=f"1 to {core.MAX_READINGS}"),
        Input("every", "Seconds between readings", value="2", help=f"1 to {core.MAX_INTERVAL}; at most 10 minutes in all"),
        Input("unit", "Show in", "select", value=core.C, options=core.UNITS),
        Input("warn", "Warn at (°C)", value="85", help="30 to 120. Most CPUs slow themselves down near 95-100 °C"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
