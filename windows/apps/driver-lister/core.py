"""Driver Lister core: a report of the installed device drivers (version, date, provider, signature) and of
devices Device Manager marks with a problem, with the meaning of each problem code.

One PowerShell script reads Win32_PnPSignedDriver (one row per device and its driver) and the Win32_PnPEntity
devices whose ConfigManagerErrorCode is not 0, and prints JSON. This module filters, judges age and explains
the codes, so it is tested with sample output on any computer. Nothing is installed or changed.
"""
from __future__ import annotations

import base64
import json
import re
from datetime import date

from smallapps_win.spec import Result, fail, number

ALL, PROBLEMS, OLD, UNSIGNED = "All drivers", "Devices with problems", "Old drivers", "Unsigned drivers"
SHOW = [ALL, PROBLEMS, OLD, UNSIGNED]
MAX_SEARCH = 100
INBOX_DATE = "2006-06-21"   # the placeholder date Microsoft gives many built-in Windows drivers

SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
$d = @(Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceName } |
  Select-Object DeviceName, DeviceClass, Manufacturer, DriverProviderName, DriverVersion, IsSigned, InfName, DeviceID,
    @{n='DriverDate';e={ if ($_.DriverDate) { $_.DriverDate.ToString('yyyy-MM-dd') } else { $null } }})
$p = @(Get-CimInstance Win32_PnPEntity | Where-Object { $_.ConfigManagerErrorCode -ne 0 } |
  Select-Object Name, PNPClass, DeviceID, ConfigManagerErrorCode)
[ordered]@{ drivers = $d; problems = $p } | ConvertTo-Json -Depth 3 -Compress
"""

# Device Manager error codes (Microsoft: "Error codes in Device Manager in Windows")
CODES = {
    1: "not configured correctly", 3: "driver may be corrupted, or the PC is low on memory", 10: "cannot start",
    12: "cannot find enough free resources", 14: "needs a restart to work", 18: "needs its drivers reinstalled",
    19: "its registry settings are incomplete or damaged", 21: "Windows is removing this device",
    22: "disabled", 24: "not present, not working properly, or drivers missing", 28: "drivers are not installed",
    29: "disabled because the firmware did not give it resources", 31: "Windows cannot load its drivers",
    32: "its driver (service) is disabled", 33: "Windows cannot work out which resources it needs",
    34: "needs manual configuration", 35: "the firmware lacks information to set it up",
    37: "its driver could not start up", 38: "an earlier copy of the driver is still in memory",
    39: "the driver may be corrupted or missing", 40: "registry information for its driver is missing or wrong",
    41: "the driver loaded but cannot find the hardware", 42: "a duplicate device is already running",
    43: "stopped because it reported problems", 44: "a program or service shut it down",
    45: "not connected to the computer right now", 46: "not available while Windows shuts down",
    47: "prepared for safe removal: unplug it and plug it in again",
    48: "blocked because of known problems: get a newer driver from the maker",
    49: "the system registry is too large to start new devices",
    52: "Windows cannot verify the driver's digital signature",
}
INFO_CODES = {22, 45}       # disabled on purpose / unplugged: worth knowing, not a fault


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


def _text(x) -> str:
    return " ".join(str(x).split()) if x is not None else ""


def parse_date(s) -> date | None:
    """'2023-05-17', WMI '20230517000000.******+000' or '/Date(1684281600000)/'."""
    t = _text(s)
    m = re.fullmatch(r"/Date\((-?\d+)[^)]*\)/", t)
    if m:
        from datetime import datetime, timedelta
        try:
            return (datetime(1970, 1, 1) + timedelta(milliseconds=int(m[1]))).date()
        except (OverflowError, ValueError):
            return None
    m = re.match(r"(\d{4})-?(\d{2})-?(\d{2})", t)
    if not m:
        return None
    try:
        return date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return None


def code_text(code: int) -> str:
    return f"Code {code}: {CODES.get(code, 'see Device Manager for details')}"


def load(text: str) -> dict:
    t = (text or "").strip().lstrip("\ufeff")
    if not t:
        fail("Windows returned no driver list. PowerShell may be blocked on this PC.")
    try:
        data = json.loads(t)
    except ValueError:
        fail("Windows returned a driver list this app could not read: " + " ".join(t.split())[:160])
    if not isinstance(data, dict):
        fail("Windows returned a driver list this app could not read.")
    return data


def options(v: dict) -> tuple[str, str, float]:
    show = v.get("show") or ALL
    if show not in SHOW:
        fail("Choose which drivers to show.")
    search = _text(v.get("search")).lower()
    if len(search) > MAX_SEARCH:
        fail(f"The search text is too long (at most {MAX_SEARCH} characters).")
    years = number(_text(v.get("years")) or "5", "Old after (years)", minimum=1, maximum=30)
    return show, search, years


def is_microsoft(provider: str) -> bool:
    return provider.lower().startswith("microsoft")


def report(data: dict, v: dict, today: date) -> Result:
    show, search, years = options(v)
    hide_ms = bool(v.get("hide_ms"))
    problems = {}
    for p in as_list(data.get("problems")):
        code = p.get("ConfigManagerErrorCode")
        if isinstance(code, int) and not isinstance(code, bool) and code != 0:
            problems[_text(p.get("DeviceID")).upper()] = (code, p)
    devices = []
    for d in as_list(data.get("drivers")):
        provider = _text(d.get("DriverProviderName")) or _text(d.get("Manufacturer"))
        when = parse_date(d.get("DriverDate"))
        age = (today - when).days / 365.25 if when and when <= today else None
        signed = d.get("IsSigned")
        dev_id = _text(d.get("DeviceID")).upper()
        prob = problems.pop(dev_id, None)
        devices.append({"name": _text(d.get("DeviceName")), "cls": _text(d.get("DeviceClass")), "provider": provider,
                        "version": _text(d.get("DriverVersion")), "date": when, "age": age,
                        "signed": "yes" if signed is True else "NO" if signed is False else "?",
                        "inf": _text(d.get("InfName")), "code": prob[0] if prob else 0})
    for code, p in problems.values():        # problem devices with no driver at all (e.g. Code 28)
        devices.append({"name": _text(p.get("Name")) or "Unknown device", "cls": _text(p.get("PNPClass")),
                        "provider": "", "version": "", "date": None, "age": None, "signed": "?", "inf": "",
                        "code": code})
    if not devices:
        fail("Windows listed no device drivers.")
    is_old = lambda x: x["age"] is not None and x["age"] >= years and not is_microsoft(x["provider"])
    shown = []
    for x in devices:
        if hide_ms and is_microsoft(x["provider"]) and not x["code"]:
            continue
        if search and not any(search in x[k].lower() for k in ("name", "cls", "provider", "inf")):
            continue
        if show == PROBLEMS and not x["code"]:
            continue
        if show == OLD and not is_old(x):
            continue
        if show == UNSIGNED and x["signed"] != "NO":
            continue
        shown.append(x)
    shown.sort(key=lambda x: (x["code"] == 0 or x["code"] in INFO_CODES, x["cls"].lower(), x["name"].lower()))
    rows = []
    for x in shown:
        status = code_text(x["code"]) if x["code"] else ("old" if is_old(x) else "OK")
        rows.append([x["name"], x["cls"] or "—", x["provider"] or "—", x["version"] or "—",
                     x["date"].isoformat() if x["date"] else "—",
                     f"{x['age']:.1f} years" if x["age"] is not None else "—", x["signed"], status])
    faults = [x for x in devices if x["code"] and x["code"] not in INFO_CODES]
    items = [("Drivers listed", f"{len(rows)} of {len(devices)}"),
             ("Devices with problems", str(len(faults)) + (f" (first: {faults[0]['name']}, "
                                                            f"{code_text(faults[0]['code'])})" if faults else "")),
             (f"Non-Microsoft drivers {years:g}+ years old", str(sum(1 for x in devices if is_old(x)))),
             ("Unsigned drivers", str(sum(1 for x in devices if x["signed"] == "NO")))]
    note = (f"Many built-in Microsoft drivers show {INBOX_DATE}; that is a placeholder date, not their age, so "
            "Microsoft drivers are never counted as old. Get newer drivers from the PC or device maker's website "
            "or Windows Update, not from 'driver updater' download sites.")
    if not rows:
        note = "Nothing matches these choices. " + note
    return Result(items=items, columns=["Device", "Class", "Provider", "Version", "Date", "Age", "Signed", "Status"],
                  rows=rows, note=note)


def run(v: dict, runner, today: date) -> Result:
    options(v)
    code, out, err = runner(powershell_args(SCRIPT))
    if code != 0 and not (out or "").strip():
        fail("PowerShell could not list the drivers. " + " ".join(str(err or "").split())[:200])
    return report(load(out), v, today)
