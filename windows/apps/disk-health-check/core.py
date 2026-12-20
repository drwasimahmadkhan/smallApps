"""Disk Health Check core: the SMART health status Windows reports for each physical drive, with the
temperature, wear and error counters where the drive gives them.

One PowerShell script reads:
  Win32_DiskDrive                 Status = "OK" or "Pred Fail" (the drive's own SMART failure prediction)
  Get-PhysicalDisk                HealthStatus, OperationalStatus, media and bus type, size
  Get-StorageReliabilityCounter   temperature, wear (SSD life used), power-on hours, read/write errors
                                  (Windows shows these to administrators only)
and prints JSON. This module joins the three by disk number and judges each drive, so it is tested with
sample output on any computer. Nothing on the drives is changed.
"""
from __future__ import annotations

import base64
import json
import re

from smallapps_win.spec import Result, fail, number

SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
  [Security.Principal.WindowsBuiltInRole]::Administrator)
$drives = @(Get-CimInstance Win32_DiskDrive | Select-Object Index, Model, Status, Size, InterfaceType, MediaType)
$disks = @(Get-PhysicalDisk | ForEach-Object {
  $r = $null
  try { $r = $_ | Get-StorageReliabilityCounter -ErrorAction Stop |
        Select-Object Temperature, TemperatureMax, Wear, PowerOnHours, ReadErrorsTotal, ReadErrorsUncorrected,
                      WriteErrorsTotal, WriteErrorsUncorrected } catch { }
  [ordered]@{ DeviceId = [string]$_.DeviceId; FriendlyName = $_.FriendlyName; MediaType = [string]$_.MediaType;
    BusType = [string]$_.BusType; HealthStatus = [string]$_.HealthStatus;
    OperationalStatus = @($_.OperationalStatus | ForEach-Object { [string]$_ }); Size = $_.Size; Reliability = $r }
})
[ordered]@{ admin = $admin; drives = $drives; disks = $disks } | ConvertTo-Json -Depth 5 -Compress
"""

# MSFT_PhysicalDisk codes (PowerShell may give the number or the name)
HEALTH = {"0": "Healthy", "1": "Warning", "2": "Unhealthy", "5": "Unknown"}
MEDIA = {"0": "Unspecified", "3": "HDD", "4": "SSD", "5": "SCM"}
BUS = {"0": "Unknown", "1": "SCSI", "2": "ATAPI", "3": "ATA", "4": "1394", "5": "SSA", "6": "Fibre Channel",
       "7": "USB", "8": "RAID", "9": "iSCSI", "10": "SAS", "11": "SATA", "12": "SD", "13": "MMC", "14": "Virtual",
       "15": "File Backed Virtual", "16": "Storage Spaces", "17": "NVMe", "18": "SCM", "19": "UFS"}
OPERATIONAL = {"2": "OK", "3": "Degraded", "5": "Predictive Failure", "6": "Error", "10": "Stopped",
               "11": "In Service", "53264": "Online", "53265": "Not Ready", "53266": "No Media",
               "53267": "Offline", "53268": "Failed"}
BAD_OPERATIONAL = {"Degraded", "Predictive Failure", "Error", "Failed", "Not Ready"}
REMOVABLE_BUSES = {"USB", "SD", "MMC", "1394"}
GOOD, WATCH, BAD, UNKNOWN = "Healthy", "Keep an eye on it", "Back up now: the drive may fail", "Unknown"


def powershell_args(script: str) -> list[str]:
    prefix = "$ProgressPreference='SilentlyContinue';[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding $false;"
    enc = base64.b64encode((prefix + script).encode("utf-16-le")).decode("ascii")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc]


def as_list(x) -> list:
    if x is None:
        return []
    if isinstance(x, dict):
        return [x]
    return [i for i in x if isinstance(i, dict)] if isinstance(x, list) else []


def to_int(x) -> int | None:
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return int(x) if x == x and abs(x) < 1e20 else None
    s = str(x).strip()
    return int(s) if re.fullmatch(r"-?\d{1,20}", s) else None


def code_name(value, table: dict) -> str:
    """'4' -> 'SSD'; 'SSD' -> 'SSD'; unknown numbers -> 'code 99'."""
    s = str(value if value is not None else "").strip()
    if not s:
        return "Unknown"
    if s in table:
        return table[s]
    return f"code {s}" if s.isdigit() else s


def gb(n) -> str:
    b = to_int(n)
    if not b or b <= 0:
        return "—"
    return f"{b / 1000 ** 4:.2f} TB" if b >= 1000 ** 4 else f"{b / 1000 ** 3:.0f} GB"


def load(text: str) -> dict:
    t = (text or "").strip().lstrip("\ufeff")
    if not t:
        fail("Windows returned no drive details. PowerShell may be blocked on this PC.")
    try:
        data = json.loads(t)
    except ValueError:
        fail("Windows returned drive details this app could not read: " + " ".join(t.split())[:160])
    if not isinstance(data, dict):
        fail("Windows returned drive details this app could not read.")
    return data


def judge(disk: dict, drive: dict, temp_limit: float, wear_limit: float) -> tuple[str, list[str]]:
    """(verdict, reasons) for one drive."""
    bad, watch = [], []
    smart = str(drive.get("Status") or "").strip()
    if smart and smart.upper() not in ("OK", "UNKNOWN"):
        bad.append(f"the drive's own SMART check says \"{smart}\"")
    health = code_name(disk.get("HealthStatus"), HEALTH)
    if health == "Unhealthy":
        bad.append("Windows marks it Unhealthy")
    elif health == "Warning":
        watch.append("Windows shows a health warning")
    raw = disk.get("OperationalStatus")
    raw = raw if isinstance(raw, list) else [] if raw in (None, "") else [raw]
    for o in (code_name(x, OPERATIONAL) for x in raw):
        if o in BAD_OPERATIONAL:
            bad.append(f"its status is {o}")
    rel = disk.get("Reliability") if isinstance(disk.get("Reliability"), dict) else {}
    unc = sum(to_int(rel.get(k)) or 0 for k in ("ReadErrorsUncorrected", "WriteErrorsUncorrected"))
    if unc > 0:
        bad.append(f"{unc:,} read/write errors could not be corrected")
    wear = to_int(rel.get("Wear"))
    if wear is not None and 0 <= wear <= 100 and wear >= wear_limit:
        (bad if wear >= 100 else watch).append(f"{wear}% of its rated life is used")
    temp = to_int(rel.get("Temperature"))
    if temp is not None and 0 < temp < 150 and temp >= temp_limit:
        watch.append(f"it is hot ({temp} °C)")
    if bad:
        return BAD, bad + watch
    if watch:
        return WATCH, watch
    if not smart and health in ("Unknown",):
        return UNKNOWN, ["Windows gave no health status for this drive"]
    return GOOD, []


def check(data: dict, v: dict) -> Result:
    temp_limit, wear_limit = options(v)
    show_removable = bool(v.get("removable"))
    drives = {str(to_int(d.get("Index"))): d for d in as_list(data.get("drives")) if to_int(d.get("Index")) is not None}
    disks = as_list(data.get("disks"))
    # drives Get-PhysicalDisk did not list (older systems) still get their SMART status
    listed = {str(d.get("DeviceId")) for d in disks}
    disks += [{"DeviceId": k, "FriendlyName": d.get("Model")} for k, d in drives.items() if k not in listed]
    if not disks:
        fail("Windows did not list any drives. Try running the app as administrator.")
    admin = bool(data.get("admin"))
    rows, summary, hidden = [], [], 0
    worst = GOOD
    order = {GOOD: 0, UNKNOWN: 1, WATCH: 2, BAD: 3}
    for disk in sorted(disks, key=lambda d: (to_int(d.get("DeviceId")) is None, to_int(d.get("DeviceId")) or 0)):
        num = str(disk.get("DeviceId"))
        drive = drives.get(num, {})
        bus = code_name(disk.get("BusType") or drive.get("InterfaceType"), BUS)
        if bus in REMOVABLE_BUSES and not show_removable:
            hidden += 1
            continue
        name = " ".join(str(disk.get("FriendlyName") or drive.get("Model") or "Drive").split())
        verdict, why = judge(disk, drive, temp_limit, wear_limit)
        worst = max(worst, verdict, key=order.get)
        rel = disk.get("Reliability") if isinstance(disk.get("Reliability"), dict) else {}
        temp, wear, hours = to_int(rel.get("Temperature")), to_int(rel.get("Wear")), to_int(rel.get("PowerOnHours"))
        media = code_name(disk.get("MediaType"), MEDIA)
        rows.append([f"Disk {num}", name, f"{media} · {bus}", gb(disk.get("Size") or drive.get("Size")),
                     str(drive.get("Status") or "—"),
                     code_name(disk["HealthStatus"], HEALTH) if disk.get("HealthStatus") not in (None, "") else "—",
                     f"{temp} °C" if temp and 0 < temp < 150 else "—",
                     f"{wear}%" if wear is not None and 0 <= wear <= 100 else "—",
                     f"{hours:,} h (~{hours / 8766:.1f} years)" if hours and hours > 0 else "—",
                     verdict + (": " + "; ".join(why) if why else "")])
        summary.append(f"Disk {num} {verdict.lower() if verdict == GOOD else verdict}")
    if not rows:
        fail("Only USB/SD drives were found; tick 'Include USB and SD card drives' to check them.")
    items = [("Overall", worst), ("Drives checked", str(len(rows))),
             ("Details", "complete" if admin else "partial: run as administrator for temperature, wear and errors")]
    note = []
    if worst == BAD:
        note.append("Copy your important files to another drive or cloud storage now, then replace the drive.")
    if hidden:
        note.append(f"{hidden} USB/SD drive{'s' if hidden != 1 else ''} not shown.")
    note.append("Windows shows the drive's overall SMART verdict, not every SMART attribute (such as reallocated "
                "sectors); a drive can pass and still fail, so keep backups. Wear is the share of rated SSD life used.")
    return Result(items=items, columns=["Disk", "Model", "Type", "Size", "SMART status", "Windows health",
                                        "Temperature", "Wear", "Powered on", "Verdict"],
                  rows=rows, note=" ".join(note))


def options(v: dict) -> tuple[float, float]:
    temp = number(str(v.get("temp") or "").strip() or "60", "Temperature warning", minimum=30, maximum=100)
    wear = number(str(v.get("wear") or "").strip() or "80", "Wear warning", minimum=1, maximum=100)
    return temp, wear


def run(v: dict, runner) -> Result:
    options(v)                      # refuse bad numbers before running anything
    code, out, err = runner(powershell_args(SCRIPT))
    if code != 0 and not (out or "").strip():
        fail("PowerShell could not read the drives. " + " ".join(str(err or "").split())[:200])
    return check(load(out), v)
