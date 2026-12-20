"""System Info Viewer core: CPU, RAM, disk and Windows details from one PowerShell (CIM) query.

The app runs one PowerShell script that reads the standard WMI/CIM classes (Win32_OperatingSystem,
Win32_ComputerSystem, Win32_Processor, Win32_PhysicalMemory, Win32_PhysicalMemoryArray, Win32_LogicalDisk,
Win32_VideoController, Win32_BIOS) and prints them as JSON. Everything here parses that JSON and turns it into
plain lines, so it is tested on any computer with sample output. Nothing is changed on the PC.
"""
from __future__ import annotations

import base64
import json
import re
from datetime import datetime, timedelta

from smallapps_win.spec import Result, fail, number

ALL, SUMMARY = "Everything", "Summary only"
SHOW = [ALL, SUMMARY]
LOCAL, ALL_DRIVES = "Local disks only", "All drives (also USB, network, DVD)"
DRIVES = [LOCAL, ALL_DRIVES]
BINARY, DECIMAL = "GB as Windows shows them (1 GB = 1024³ bytes)", "GB as printed on the box (1 GB = 1000³ bytes)"
UNITS = [BINARY, DECIMAL]

DRIVE_TYPES = {0: "Unknown", 1: "No root folder", 2: "Removable (USB/SD)", 3: "Local disk", 4: "Network drive",
               5: "CD/DVD", 6: "RAM disk"}
# SMBIOS 3.x memory type codes (Win32_PhysicalMemory.SMBIOSMemoryType)
MEMORY_TYPES = {18: "DDR", 19: "DDR2", 20: "DDR2 FB-DIMM", 24: "DDR3", 25: "FBD2", 26: "DDR4", 27: "LPDDR",
                28: "LPDDR2", 29: "LPDDR3", 30: "LPDDR4", 32: "HBM", 33: "HBM2", 34: "DDR5", 35: "LPDDR5"}
WIN10_END = "14 October 2025"

SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
function D($t) { if ($t) { $t.ToString('yyyy-MM-ddTHH:mm:ss') } else { $null } }
$os = Get-CimInstance Win32_OperatingSystem
$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$out = [ordered]@{
  os = $os | Select-Object Caption, Version, BuildNumber, OSArchitecture, CSName, TotalVisibleMemorySize,
       FreePhysicalMemory, @{n='InstallDate';e={D $_.InstallDate}}, @{n='LastBootUpTime';e={D $_.LastBootUpTime}}
  release = [ordered]@{ DisplayVersion = $cv.DisplayVersion; ReleaseId = $cv.ReleaseId; UBR = $cv.UBR }
  cs = Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model, TotalPhysicalMemory, SystemType
  cpu = @(Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors,
          MaxClockSpeed, LoadPercentage)
  mem = @(Get-CimInstance Win32_PhysicalMemory | Select-Object Capacity, Speed, ConfiguredClockSpeed,
          SMBIOSMemoryType, Manufacturer, DeviceLocator)
  slots = @(Get-CimInstance Win32_PhysicalMemoryArray | Select-Object MemoryDevices)
  disks = @(Get-CimInstance Win32_LogicalDisk | Select-Object DeviceID, DriveType, FileSystem, Size, FreeSpace,
           VolumeName)
  gpu = @(Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion)
  bios = Get-CimInstance Win32_BIOS | Select-Object SMBIOSBIOSVersion, Manufacturer
}
$out | ConvertTo-Json -Depth 4 -Compress
"""


def powershell_args(script: str) -> list[str]:
    """powershell.exe arguments that run `script` and print UTF-8 (the script travels base64 encoded, so no
    quoting problems)."""
    prefix = "$ProgressPreference='SilentlyContinue';[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding $false;"
    enc = base64.b64encode((prefix + script).encode("utf-16-le")).decode("ascii")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc]


def as_list(x) -> list:
    """ConvertTo-Json writes one item as an object and none as null: always give a list of dicts."""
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


def parse_date(s) -> datetime | None:
    """'2026-12-17T09:30:00', '/Date(1702800000000)/' (older PowerShell) or WMI '20261217093000.000000+300'."""
    t = str(s or "").strip()
    if not t:
        return None
    m = re.fullmatch(r"/Date\((-?\d+)(?:[+-]\d{4})?\)/", t)
    if m:
        try:
            return datetime(1970, 1, 1) + timedelta(milliseconds=int(m[1]))
        except (OverflowError, ValueError):
            return None
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})\.\d+[+-]\d+", t)
    if m:
        try:
            return datetime(*map(int, m.groups()))
        except ValueError:
            return None
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})(?:\.\d+)?", t)
    if m:
        try:
            return datetime(*map(int, m.groups()))
        except ValueError:
            return None
    return None


def load(text: str) -> dict:
    t = (text or "").strip().lstrip("\ufeff")
    if not t:
        fail("Windows returned no system details. PowerShell may be blocked on this PC.")
    try:
        data = json.loads(t)
    except ValueError:
        fail("Windows returned system details this app could not read: " + " ".join(t.split())[:160])
    if not isinstance(data, dict):
        fail("Windows returned system details this app could not read.")
    return data


def size(n, units: str) -> str:
    """Bytes as GB/TB in the chosen units ('—' when unknown)."""
    b = to_int(n)
    if b is None or b < 0:
        return "—"
    base = 1000 if units == DECIMAL else 1024
    for unit in ("bytes", "KB", "MB", "GB", "TB", "PB"):
        if b < base or unit == "PB":
            return f"{b} bytes" if unit == "bytes" else f"{b:.1f} {unit}"
        b /= base
    return "—"


def duration(td: timedelta) -> str:
    mins = int(td.total_seconds() // 60)
    d, rest = divmod(mins, 1440)
    h, m = divmod(rest, 60)
    parts = ([f"{d} day{'s' if d != 1 else ''}"] if d else []) + ([f"{h} h"] if h or d else []) + [f"{m} min"]
    return " ".join(parts)


def windows_name(os_: dict, rel: dict) -> str:
    cap = str(os_.get("Caption") or "Windows").replace("Microsoft ", "").strip()
    ver = str(rel.get("DisplayVersion") or rel.get("ReleaseId") or "").strip()
    build = str(os_.get("BuildNumber") or "").strip()
    ubr = to_int(rel.get("UBR"))
    b = f"build {build}.{ubr}" if build and ubr is not None else (f"build {build}" if build else "")
    arch = os_.get("OSArchitecture")
    extra = ", ".join(x for x in (arch if isinstance(arch, str) else "", b) if x)
    return f"{cap} {ver}".strip() + (f" ({extra})" if extra else "")


def summarise(data: dict, v: dict, now: datetime) -> Result:
    show = v.get("show") or ALL
    if show not in SHOW:
        fail("Choose what to show.")
    drives = v.get("drives") or LOCAL
    if drives not in DRIVES:
        fail("Choose which drives to show.")
    units = v.get("units") or BINARY
    if units not in UNITS:
        fail("Choose the size units.")
    low = number(v.get("low_space") if str(v.get("low_space", "")).strip() else "10",
                 "Low disk space warning", minimum=0, maximum=100)

    os_ = data.get("os") if isinstance(data.get("os"), dict) else {}
    rel = data.get("release") if isinstance(data.get("release"), dict) else {}
    cs = data.get("cs") if isinstance(data.get("cs"), dict) else {}
    bios = data.get("bios") if isinstance(data.get("bios"), dict) else {}
    cpus, mods, gpus = as_list(data.get("cpu")), as_list(data.get("mem")), as_list(data.get("gpu"))
    if not os_ and not cpus:
        fail("Windows did not report any system details (the CIM/WMI service may be stopped).")
    rows: list[list[str]] = []
    warnings: list[str] = []

    # --- Windows ---
    win = windows_name(os_, rel)
    rows.append(["Windows", "Edition and version", win])
    rows.append(["Windows", "Computer name", str(os_.get("CSName") or "—")])
    maker = " ".join(str(x).strip() for x in (cs.get("Manufacturer"), cs.get("Model")) if x and str(x).strip())
    rows.append(["Windows", "Make and model", maker or "—"])
    inst = parse_date(os_.get("InstallDate"))
    rows.append(["Windows", "Installed on", inst.strftime("%d %b %Y") if inst else "—"])
    boot = parse_date(os_.get("LastBootUpTime"))
    uptime = duration(now - boot) if boot and boot <= now else "—"
    rows.append(["Windows", "Last started", boot.strftime("%d %b %Y %H:%M") if boot else "—"])
    rows.append(["Windows", "Running for", uptime])
    if bios.get("SMBIOSBIOSVersion"):
        rows.append(["Windows", "BIOS version", f"{bios.get('Manufacturer') or ''} {bios['SMBIOSBIOSVersion']}".strip()])
    build = to_int(os_.get("BuildNumber"))
    if "windows 10" in win.lower() and (build is None or build < 22000):
        warnings.append(f"Windows 10 support ended on {WIN10_END}: it no longer gets security updates unless "
                        "you have Extended Security Updates. Consider upgrading to Windows 11 if the PC supports it.")
    if boot and boot <= now and now - boot > timedelta(days=14):
        warnings.append(f"The PC has not restarted for {uptime}; a restart finishes pending updates (Shut down "
                        "does not count when Windows' Fast Startup is on; use Restart).")

    # --- CPU ---
    cpu_line = "—"
    for i, c in enumerate(cpus, 1):
        name = " ".join(str(c.get("Name") or "Unknown processor").split())
        cores, threads = to_int(c.get("NumberOfCores")), to_int(c.get("NumberOfLogicalProcessors"))
        mhz, load_ = to_int(c.get("MaxClockSpeed")), to_int(c.get("LoadPercentage"))
        tag = "Processor" if len(cpus) == 1 else f"Processor {i}"
        rows.append(["CPU", tag, name])
        ct = f"{cores if cores is not None else '?'} cores, {threads if threads is not None else '?'} threads"
        rows.append(["CPU", "Cores", ct])
        if mhz:
            rows.append(["CPU", "Base speed", f"{mhz / 1000:.2f} GHz"])
        if load_ is not None and 0 <= load_ <= 100:
            rows.append(["CPU", "Load right now", f"{load_}%"])
        if i == 1:
            cpu_line = f"{name} ({ct})"

    # --- RAM ---
    total = to_int(cs.get("TotalPhysicalMemory"))
    vis_kb, free_kb = to_int(os_.get("TotalVisibleMemorySize")), to_int(os_.get("FreePhysicalMemory"))
    installed = sum(to_int(m.get("Capacity")) or 0 for m in mods)
    ram_line = size(installed or total, units)
    if vis_kb and free_kb is not None and 0 <= free_kb <= vis_kb:
        used_pct = round(100 * (vis_kb - free_kb) / vis_kb)
        ram_line += f", {used_pct}% in use"
        rows.append(["RAM", "In use now", f"{size((vis_kb - free_kb) * 1024, units)} of "
                     f"{size(vis_kb * 1024, units)} usable ({used_pct}%)"])
        if used_pct >= 90:
            warnings.append(f"RAM is {used_pct}% full; close some programs or consider adding RAM.")
    rows.append(["RAM", "Installed", size(installed or total, units)])
    slots = sum(to_int(s.get("MemoryDevices")) or 0 for s in as_list(data.get("slots")))
    if mods:
        rows.append(["RAM", "Memory sticks", str(len(mods))])
    if slots and slots >= len(mods):
        rows.append(["RAM", "Slots (as the BIOS reports)", f"{slots} total, {slots - len(mods)} free"])
    for m in mods:
        kind = MEMORY_TYPES.get(to_int(m.get("SMBIOSMemoryType")) or -1, "")
        speed = to_int(m.get("ConfiguredClockSpeed")) or to_int(m.get("Speed"))
        desc = " ".join(x for x in (size(m.get("Capacity"), units), kind, f"{speed} MT/s" if speed else "",
                                    str(m.get("Manufacturer") or "").strip()) if x)
        rows.append(["RAM", str(m.get("DeviceLocator") or "Stick").strip(), desc])

    # --- Disks ---
    disk_lines = []
    for d in sorted(as_list(data.get("disks")), key=lambda d: str(d.get("DeviceID") or "")):
        kind = to_int(d.get("DriveType"))
        if drives == LOCAL and kind != 3:
            continue
        dev = str(d.get("DeviceID") or "?")
        tot, free = to_int(d.get("Size")), to_int(d.get("FreeSpace"))
        label = DRIVE_TYPES.get(kind if kind is not None else 0, "Unknown")
        name = f"{dev} {d.get('VolumeName') or ''}".strip()
        if not tot or free is None or free < 0 or free > tot:
            rows.append(["Disk", name, f"{label}, no disk or size unknown"])
            continue
        free_pct = 100 * free / tot
        line = f"{size(free, units)} free of {size(tot, units)} ({free_pct:.0f}% free), {d.get('FileSystem') or '?'}, {label}"
        rows.append(["Disk", name, line])
        disk_lines.append(f"{dev} {size(free, units)} free of {size(tot, units)}")
        if free_pct < low:
            warnings.append(f"Drive {dev} is low on space: only {free_pct:.0f}% free. Empty the Recycle Bin, "
                            "run Disk Cleanup or move big files.")

    # --- Graphics ---
    for g in gpus:
        if g.get("Name"):
            rows.append(["Graphics", str(g["Name"]).strip(), f"driver {g.get('DriverVersion') or '?'}"])

    items = [("Windows", win), ("CPU", cpu_line), ("RAM", ram_line),
             ("Disks", "; ".join(disk_lines) or "none shown"), ("Running for", uptime)]
    if show == SUMMARY:
        rows = []
    note = " ".join(warnings) or "No problems spotted."
    if units == BINARY:
        note += " Sizes use 1 GB = 1024³ bytes like Windows, so a '512 GB' SSD shows about 476 GB."
    return Result(items=items, columns=["Section", "Detail", "Value"] if rows else [], rows=rows, note=note)


def run(v: dict, runner, now: datetime) -> Result:
    """runner(args) -> (exit code, stdout text, stderr text)."""
    # check the options before running anything
    number(str(v.get("low_space", "")).strip() or "10", "Low disk space warning", minimum=0, maximum=100)
    code, out, err = runner(powershell_args(SCRIPT))
    if code != 0 and not (out or "").strip():
        fail("PowerShell could not read the system details. " + " ".join(str(err or "").split())[:200])
    return summarise(load(out), v, now)
