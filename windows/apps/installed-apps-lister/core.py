"""Installed Apps Lister core: turn the Windows "Uninstall" registry entries (and, if wanted, Microsoft Store
packages) into a clean list of programs, and save it as a CSV file.

Windows keeps one registry key per installed program under
  HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall           (64-bit programs, all users)
  HKLM\\SOFTWARE\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall (32-bit programs, all users)
  HKCU\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall           (programs for the current user only)
This is the same list "Apps & features" / "Programs and Features" shows. app.py reads the keys; this module
filters, de-duplicates, sorts and writes them, so it is tested with sample entries on any computer.
"""
from __future__ import annotations

import base64
import csv
import json
import re
from datetime import date
from pathlib import Path

from smallapps_win.files import csv_safe_cell, output_file, write_error_message
from smallapps_win.spec import Result, fail, human_size

BY_NAME, BY_DATE, BY_SIZE, BY_PUBLISHER = "Name (A to Z)", "Install date (newest first)", "Size (largest first)", "Publisher"
SORTS = [BY_NAME, BY_DATE, BY_SIZE, BY_PUBLISHER]
COLUMNS = ["Name", "Version", "Publisher", "Installed on", "Size", "Type", "For", "Uninstall command"]
UPDATE_TYPES = {"update", "hotfix", "security update", "service pack"}
MAX_SEARCH = 200

STORE_SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
@(Get-AppxPackage | Where-Object { -not $_.IsFramework -and $_.SignatureKind -ne 'System' } |
  Select-Object Name, Publisher, Version, @{n='SignatureKind';e={[string]$_.SignatureKind}}) | ConvertTo-Json -Depth 3 -Compress
"""


def powershell_args(script: str) -> list[str]:
    prefix = "$ProgressPreference='SilentlyContinue';[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding $false;"
    enc = base64.b64encode((prefix + script).encode("utf-16-le")).decode("ascii")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc]


def _text(x) -> str:
    return " ".join(str(x).split()) if x is not None else ""


def _int(x) -> int | None:
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, int):
        return x
    s = str(x).strip()
    return int(s) if re.fullmatch(r"\d{1,15}", s) else None


def install_date(raw) -> str:
    """'20231105' (the usual registry form) or '2023-11-05' -> '2023-11-05'; anything else -> ''."""
    s = str(raw or "").strip()
    m = re.fullmatch(r"(\d{4})-?(\d{2})-?(\d{2})", s)
    if not m:
        return ""
    try:
        d = date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return ""
    return d.isoformat() if 1990 <= d.year <= 2100 else ""


def from_registry(entries: list[dict], include_updates: bool) -> list[dict]:
    """Programs from raw Uninstall entries: {'scope': 'All users'|'Current user', 'key': subkey name,
    'DisplayName':..., 'DisplayVersion':..., 'Publisher':..., 'InstallDate':..., 'EstimatedSize': KB,
    'SystemComponent': 1, 'ParentKeyName':..., 'ReleaseType':..., 'UninstallString':...}"""
    out = []
    for e in entries:
        name = _text(e.get("DisplayName"))
        if not name:
            continue                                   # leftovers with no name are hidden by Windows too
        is_update = (bool(_text(e.get("ParentKeyName"))) or _text(e.get("ReleaseType")).lower() in UPDATE_TYPES
                     or re.fullmatch(r"KB\d{6,8}", str(e.get("key") or "")) is not None)
        hidden = _int(e.get("SystemComponent")) == 1
        if (is_update or hidden) and not include_updates:
            continue
        kb = _int(e.get("EstimatedSize"))
        kind = "Update" if is_update else ("System component" if hidden else "Desktop program")
        out.append({"name": name, "version": _text(e.get("DisplayVersion")), "publisher": _text(e.get("Publisher")),
                    "date": install_date(e.get("InstallDate")), "bytes": kb * 1024 if kb else 0, "type": kind,
                    "for": _text(e.get("scope")) or "All users",
                    "uninstall": _text(e.get("QuietUninstallString") or e.get("UninstallString"))})
    return out


def publisher_name(dn: str) -> str:
    """'CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, C=US' -> 'Microsoft Corporation'."""
    parts = dict((k.strip().upper(), v.strip().strip('"')) for k, _, v in
                 (p.partition("=") for p in re.split(r",(?=\s*[A-Za-z]+=)", dn or "")) if v)
    return parts.get("O") or parts.get("CN") or _text(dn)


def from_store(text: str) -> list[dict]:
    t = (text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    try:
        data = json.loads(t)
    except ValueError:
        fail("Windows returned the Microsoft Store app list in a form this app could not read.")
    data = [data] if isinstance(data, dict) else data if isinstance(data, list) else []
    return [{"name": _text(p.get("Name")), "version": _text(p.get("Version")),
             "publisher": publisher_name(str(p.get("Publisher") or "")), "date": "", "bytes": 0,
             "type": "Microsoft Store app", "for": "Current user", "uninstall": ""}
            for p in data if isinstance(p, dict) and _text(p.get("Name"))]


def dedupe(apps: list[dict]) -> list[dict]:
    """One row per program: the 32-bit and 64-bit lists (and old copies) often repeat the same name and version."""
    seen: dict[tuple, dict] = {}
    for a in apps:
        k = (a["name"].lower(), a["version"].lower())
        if k not in seen:
            seen[k] = a
        else:
            b = seen[k]
            for f in ("publisher", "date", "uninstall"):
                b[f] = b[f] or a[f]
            b["bytes"] = b["bytes"] or a["bytes"]
            if a["for"] != b["for"] and "Current user" in (a["for"], b["for"]):
                b["for"] = "All users and current user"
    return list(seen.values())


def sort_apps(apps: list[dict], how: str) -> list[dict]:
    by_name = sorted(apps, key=lambda a: (a["name"].lower(), a["version"]))
    if how == BY_DATE:
        return sorted(by_name, key=lambda a: a["date"] or "0000", reverse=True)
    if how == BY_SIZE:
        return sorted(by_name, key=lambda a: a["bytes"], reverse=True)
    if how == BY_PUBLISHER:
        return sorted(by_name, key=lambda a: (a["publisher"] == "", a["publisher"].lower()))
    return by_name


def row(a: dict) -> list[str]:
    return [a["name"], a["version"], a["publisher"], a["date"], human_size(a["bytes"]) if a["bytes"] else "",
            a["type"], a["for"], a["uninstall"]]


def write_csv(path: Path, apps: list[dict]) -> None:
    """Write a new CSV (Excel-friendly UTF-8). Mode 'x' never replaces a file that already exists."""
    try:
        with open(path, "x", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(COLUMNS)
            for a in apps:
                w.writerow([csv_safe_cell(c) for c in row(a)])
    except FileExistsError:
        fail(f"{path} already exists; it was not replaced. Choose another name.")
    except OSError as e:
        fail(write_error_message(path, e))


def build(registry: list[dict], store_text: str | None, v: dict) -> Result:
    how = v.get("sort") or BY_NAME
    if how not in SORTS:
        fail("Choose how to sort the list.")
    search = " ".join(str(v.get("search") or "").split()).lower()
    if len(search) > MAX_SEARCH:
        fail(f"The search text is too long (at most {MAX_SEARCH} characters).")
    include_updates = bool(v.get("updates"))
    apps = from_registry(registry, include_updates)
    if store_text is not None:
        apps += from_store(store_text)
    apps = dedupe(apps)
    total = len(apps)
    if search:
        apps = [a for a in apps if search in a["name"].lower() or search in a["publisher"].lower()]
    apps = sort_apps(apps, how)
    if total == 0:
        fail("Windows listed no installed programs. This app reads the Windows registry and works on Windows only.")

    saved = ""
    target = str(v.get("csv") or "").strip().strip('"')
    if target:
        if not apps:
            fail("Nothing matches the search, so no CSV file was written.")
        path = output_file(target, Path("installed-programs.csv"), ".csv")
        write_csv(path, apps)
        saved = str(path)

    big = sum(a["bytes"] for a in apps)
    newest = max((a for a in apps if a["date"]), key=lambda a: a["date"], default=None)
    items = [("Programs listed", f"{len(apps)}" + (f" of {total} (matching \"{search}\")" if search else "")),
             ("Size Windows reports", human_size(big) if big else "not reported"),
             ("Newest install", f"{newest['name']} on {newest['date']}" if newest else "—"),
             ("CSV file", saved or "not saved (choose a file, or use Export CSV)")]
    note = ("Sizes and dates are what each installer wrote in the registry; some programs leave them blank. ")
    if store_text is None:
        note += "Microsoft Store apps are not included (tick the option to add them). "
    if not include_updates:
        note += "Windows updates and hidden system components are left out."
    return Result(items=items, columns=COLUMNS, rows=[row(a) for a in apps], note=note.strip())
