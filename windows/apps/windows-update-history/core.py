"""Windows Update History core: the updates Windows installed (or failed to install), newest first.

Two sources, both read through Windows PowerShell and returned as JSON:
  Windows Update history   the Microsoft.Update.Session COM object's QueryHistory: every install or removal
                           Windows Update tried, with its date (recorded in UTC), title, result and error code.
                           This is the list Settings > Windows Update > Update history shows.
  Installed hotfixes       Get-HotFix (Win32_QuickFixEngineering): the KB packages installed in Windows itself,
                           with the date only. It also lists updates installed by hand or by an IT department,
                           but not Store apps, drivers or Defender definitions.
Result codes (OperationResultCode): 0 not started, 1 in progress, 2 succeeded, 3 succeeded with errors,
4 failed, 5 aborted. Operation: 1 install, 2 uninstall. Error codes are shown in hex as Windows prints them,
with plain words for the common ones (taken from Microsoft's Windows Update error code reference).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from smallapps_win.spec import Result, fail, number

HISTORY, HOTFIX = "Windows Update history", "Installed hotfixes (Get-HotFix)"
SOURCES = [HISTORY, HOTFIX]
ALL, FAILED, NO_DEFS, WINDOWS = ("All updates", "Failed only", "Hide daily Defender definition updates",
                                 "Windows itself only (cumulative and feature updates)")
SHOWS = [NO_DEFS, ALL, FAILED, WINDOWS]
RESULTS = {0: "Not started", 1: "In progress", 2: "Succeeded", 3: "Succeeded with errors", 4: "Failed",
           5: "Cancelled"}
OPERATIONS = {1: "Install", 2: "Uninstall", 3: "Other"}
MAX_DAYS = 3650
MAX_SEARCH = 200
LATE_DAYS = 40   # Windows gets a cumulative update every month (the second Tuesday); older than this is late
ERRORS = {
    0x80070002: "a file Windows Update needs was not found; restart and try again",
    0x80070005: "access denied; restart and try again, or run the update as administrator",
    0x80070020: "a file was in use by another program (often antivirus); restart and try again",
    0x80070070: "not enough free disk space; free some space on drive C: and try again",
    0x80070422: "the Windows Update service (or a service it needs) is disabled",
    0x80070643: "the installer stopped with a fatal error (common with .NET and Defender updates); "
                "try again after a restart",
    0x800F081F: "the files the update needs were not found (Windows' component store); "
                "run DISM /Online /Cleanup-Image /RestoreHealth as administrator",
    0x800F0831: "Windows' component store is missing an earlier package; "
                "run DISM /Online /Cleanup-Image /RestoreHealth as administrator",
    0x800F0922: "the installer failed; often too little space in the System Reserved partition, or a VPN "
                "blocking the update servers",
    0x80073712: "Windows' component store is damaged; run DISM /Online /Cleanup-Image /RestoreHealth as "
                "administrator",
    0x80240034: "the update failed to download; check the internet connection and try again",
    0x8024402C: "the update server's name could not be found; check the internet connection or proxy",
}


@dataclass
class Update:
    when: datetime | None     # UTC, or None
    day_only: date | None     # hotfixes have a date but no time
    title: str
    kb: str
    kind: str
    operation: str
    result: str
    code: int                 # HRESULT as unsigned 32-bit, 0 = none
    installed_later: bool = False


def kb_of(title: str) -> str:
    m = re.search(r"\bKB\s?(\d{6,8})\b", str(title or ""), re.IGNORECASE)
    return f"KB{m[1]}" if m else ""


def kind_of(title: str) -> str:
    t = str(title or "").lower()
    if "security intelligence update" in t or "definition update" in t:
        return "Defender definitions"
    if "antimalware platform" in t or "defender antivirus platform" in t:
        return "Defender platform"
    if "malicious software removal tool" in t:
        return "Malicious Software Removal Tool"
    if "feature update" in t:
        return "Feature update"
    if "servicing stack" in t:
        return "Servicing stack"
    if "cumulative update" in t and ".net" in t:
        return ".NET Framework"
    if "cumulative update" in t and "preview" in t:
        return "Cumulative update (optional preview)"
    if "cumulative update" in t or re.search(r"\bsecurity (monthly )?quality rollup\b", t):
        return "Cumulative update"
    if ".net" in t:
        return ".NET Framework"
    if re.fullmatch(r"[^-]+ - [^-]+ - [\w.\-]*\d[\w.\-]*", t.strip()):   # "Intel - Display - 31.0.101.4502"
        return "Driver"
    if "driver" in t:
        return "Driver"
    if "security update" in t:
        return "Security update"
    return "Other update"


def hresult(value) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return 0
    return n & 0xFFFFFFFF


def explain(code: int) -> str:
    if not code:
        return ""
    words = ERRORS.get(code)
    return f"0x{code:08X}" + (f": {words}" if words else "")


def parse_when(text) -> tuple[datetime | None, date | None]:
    s = str(text or "").strip()
    m = re.fullmatch(r"/Date\((-?\d+)(?:[+-]\d{4})?\)/", s)
    if m:
        try:
            when = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=int(m[1]))
        except OverflowError:
            return None, None
        return (when, None) if when.year >= 1990 else (None, None)     # 0001-01-01 means "no date"
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}):(\d{2})(?:\.\d+)?Z?)?", s)
    if not m:
        m2 = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)          # Get-HotFix on a US-English PC
        if not m2:
            return None, None
        try:
            return None, date(int(m2[3]), int(m2[1]), int(m2[2]))
        except ValueError:
            return None, None
    try:
        if m[4] is None:
            return None, date(int(m[1]), int(m[2]), int(m[3]))
        when = datetime(*(int(m[i]) for i in range(1, 7)), tzinfo=timezone.utc)
    except ValueError:
        return None, None
    if when.year < 1990:          # Windows writes 1899/1601 for "no date"
        return None, None
    return when, None


def load_json(text: str):
    t = str(text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave an unreadable update list. Try again.")
    if isinstance(data, dict) and "value" in data and "Count" in data:   # Windows PowerShell 5.1 array wrapper
        data = data["value"]
    if isinstance(data, dict):
        data = [data]
    return [d for d in data if isinstance(d, dict)] if isinstance(data, list) else []


def parse_history(text: str) -> list[Update]:
    out = []
    for d in load_json(text):
        title = " ".join(str(d.get("Title") or "").split())
        if not title:
            continue
        when, day = parse_when(d.get("Date"))
        op = OPERATIONS.get(_int(d.get("Operation")), "Other")
        res = RESULTS.get(_int(d.get("ResultCode")), "Unknown")
        out.append(Update(when, day, title, kb_of(title), kind_of(title), op, res, hresult(d.get("HResult"))))
    _mark_installed_later(out)
    return out


def parse_hotfixes(text: str) -> list[Update]:
    out = []
    for d in load_json(text):
        kb = str(d.get("HotFixID") or d.get("Id") or "").strip()
        if not kb:
            continue
        desc = " ".join(str(d.get("Description") or "Update").split())
        when, day = parse_when(d.get("InstalledOn"))
        kind = {"security update": "Security update", "update": "Other update",
                "hotfix": "Hotfix"}.get(desc.lower(), desc)
        out.append(Update(when, day, f"{desc} {kb}", kb if kb.upper().startswith("KB") else "", kind,
                          "Install", "Installed", 0))
    return out


def _int(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return -1


def _mark_installed_later(updates: list[Update]) -> None:
    """A failed install whose KB (or exact title) succeeded later is not a problem any more."""
    ok_times: dict[str, datetime] = {}
    for u in updates:
        if u.result in ("Succeeded", "Succeeded with errors") and u.operation == "Install" and u.when:
            k = u.kb or u.title
            ok_times[k] = max(ok_times.get(k, u.when), u.when)
    for u in updates:
        if u.result in ("Failed", "Cancelled") and u.when:
            later = ok_times.get(u.kb or u.title)
            u.installed_later = later is not None and later > u.when


def local_day(u: Update, to_local) -> date | None:
    return to_local(u.when).date() if u.when else u.day_only


def run(v: dict, fetch, now: datetime, to_local=None) -> Result:
    """fetch(source) -> JSON text. now: aware UTC datetime. to_local: UTC datetime -> PC time."""
    to_local = to_local or (lambda d: d)
    source = v.get("source") or HISTORY
    if source not in SOURCES:
        fail("Choose where to read the updates from.")
    show = v.get("show") or NO_DEFS
    if show not in SHOWS:
        fail("Choose which updates to show.")
    days = number(str(v.get("days") or "").strip() or "90", "Show the last (days)", minimum=1, maximum=MAX_DAYS,
                  integer=True)
    search = " ".join(str(v.get("search") or "").split()).lower()
    if len(search) > MAX_SEARCH:
        fail(f"The search can have at most {MAX_SEARCH} characters.")
    updates = parse_history(fetch(source)) if source == HISTORY else parse_hotfixes(fetch(source))
    if not updates:
        fail("Windows returned no update records. If updates are managed by your school or office, ask them; "
             "otherwise open Settings > Windows Update and check for updates once.")
    today = to_local(now).date()
    first_day = today - timedelta(days=days - 1)
    shown = []
    for u in updates:
        d = local_day(u, to_local)
        if d is not None and d < first_day:
            continue
        if show == FAILED and u.result not in ("Failed", "Cancelled", "Succeeded with errors"):
            continue
        if show == NO_DEFS and u.kind == "Defender definitions":
            continue
        if show == WINDOWS and u.kind not in ("Cumulative update", "Cumulative update (optional preview)",
                                              "Feature update", "Security update"):
            continue
        if search and search not in u.title.lower():
            continue
        shown.append(u)
    shown.sort(key=lambda u: (local_day(u, to_local) or date.min, u.when or datetime.min.replace(tzinfo=timezone.utc)),
               reverse=True)
    rows = []
    for u in shown:
        when = to_local(u.when).strftime("%Y-%m-%d %H:%M") if u.when else (u.day_only.isoformat() if u.day_only
                                                                            else "(no date)")
        res = u.result + (" (installed later)" if u.installed_later else "")
        rows.append([when, u.kb or "-", u.kind, res, u.operation, explain(u.code), u.title])
    failed_now = [u for u in shown if u.result in ("Failed", "Cancelled") and not u.installed_later]
    items = [("Updates shown", f"{len(shown)} of {len(updates)} (last {days} days)"),
             ("Succeeded", str(sum(u.result in ("Succeeded", "Installed") for u in shown))),
             ("Failed and not installed since", str(len(failed_now)))]
    note = []
    if source == HISTORY:
        cu = [u for u in updates if u.kind == "Cumulative update" and u.result == "Succeeded"
              and u.operation == "Install" and u.when]
        if cu:
            last = max(cu, key=lambda u: u.when)
            age = (today - to_local(last.when).date()).days
            items.append(("Last Windows cumulative update", f"{to_local(last.when):%Y-%m-%d} ({last.kb or 'no KB'}),"
                                                            f" {age} days ago"))
            if age > LATE_DAYS:
                note.append(f"The last monthly Windows update was {age} days ago; Windows normally gets one every "
                            "month. Open Settings > Windows Update and check for updates.")
        else:
            items.append(("Last Windows cumulative update", "none recorded"))
        defs = [u for u in updates if u.kind == "Defender definitions" and u.result == "Succeeded" and u.when]
        if defs:
            last = max(defs, key=lambda u: u.when)
            items.append(("Latest Defender definitions", f"{to_local(last.when):%Y-%m-%d %H:%M}"))
        note.append("Times are in this PC's time zone. Windows keeps this history until it is cleared; "
                    "updates installed by hand or by an IT department may only show under Installed hotfixes.")
    else:
        note.append("Get-HotFix lists Windows packages only (no drivers, Store apps or Defender definitions), "
                    "with the install date but no time.")
    if failed_now:
        note.insert(0, "A failed update is usually tried again automatically; the error column says what the "
                       "common codes mean.")
    if not shown:
        note.insert(0, "No update matches.")
    return Result(items=items, columns=["Date", "KB", "Kind", "Result", "Operation", "Error", "Title"], rows=rows,
                  note=" ".join(note))
