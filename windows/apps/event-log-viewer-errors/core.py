"""Event Log Viewer (errors) core: the recent critical events, errors (and, if wanted, warnings) from the
Windows System and Application logs, with plain-language notes for the common ones and a count of repeats.

One PowerShell Get-WinEvent query (built here from fixed log names and checked numbers only, never from typed
text) prints the events as JSON with UTC times. This module filters, explains, groups and converts the times
to the PC's own time zone, so it is tested with sample output on any computer. The logs are only read.
"""
from __future__ import annotations

import base64
import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone, tzinfo

from smallapps_win.spec import Result, fail, number

SYSTEM, APPLICATION, BOTH = "System", "Application", "System and Application"
LOGS = [SYSTEM, APPLICATION, BOTH]
ERRORS, WARNINGS = "Critical and errors", "Critical, errors and warnings"
LEVELS = [ERRORS, WARNINGS]
LEVEL_NAMES = {1: "Critical", 2: "Error", 3: "Warning"}
MAX_SEARCH = 100

# Plain-language notes for common events (provider without "Microsoft-Windows-", lower case; event ID).
EXPLAIN = {
    ("kernel-power", 41): "The PC restarted without shutting down properly: a power cut, a crash or holding "
                          "the power button. Frequent ones during load-shedding point to the power supply; a UPS helps.",
    ("eventlog", 6008): "The previous shutdown was unexpected (power loss or a crash).",
    ("wer-systemerrorreporting", 1001): "Windows crashed with a blue screen; a crash dump was saved.",
    ("bugcheck", 1001): "Windows crashed with a blue screen; a crash dump was saved.",
    ("disk", 7): "The disk has a bad block. Back up your files and check the drive's health.",
    ("disk", 11): "The disk controller reported an error: check the cable, or the drive may be failing.",
    ("disk", 51): "An error was found while reading or writing the page file: the disk or cable may be failing.",
    ("disk", 153): "A disk read or write had to be retried: the drive may be slow or failing.",
    ("ntfs", 55): "The file system on a drive is damaged; run 'chkdsk /f' on that drive.",
    ("service control manager", 7000): "A Windows service failed to start.",
    ("service control manager", 7001): "A service did not start because a service it needs failed.",
    ("service control manager", 7009): "A service took too long to start.",
    ("service control manager", 7011): "A service took too long to respond.",
    ("service control manager", 7023): "A service stopped with an error.",
    ("service control manager", 7024): "A service stopped with an error of its own.",
    ("service control manager", 7031): "A service stopped unexpectedly (Windows may restart it).",
    ("service control manager", 7034): "A service stopped unexpectedly.",
    ("distributedcom", 10016): "A permissions note from a Windows component; Microsoft says it is safe to ignore.",
    ("application error", 1000): "A program crashed; the message names it.",
    ("application hang", 1002): "A program stopped responding and was closed.",
    ("display", 4101): "The graphics driver stopped responding and recovered; update the graphics driver.",
    ("dns-client", 1014): "A website name could not be looked up in time; usually a short internet drop.",
}
WHEA = "The hardware reported an error (processor, memory or expansion card). Repeats need a technician."


def script(logs: list[str], levels: list[int], hours: float, max_events: int) -> str:
    names = ",".join(f"'{l}'" for l in logs)
    lv = ",".join(str(int(x)) for x in levels)
    return rf"""
$ErrorActionPreference = 'Stop'
$out = @(); $err = ''
try {{
  $out = @(Get-WinEvent -MaxEvents {int(max_events)} -FilterHashtable @{{ LogName = @({names}); Level = @({lv});
           StartTime = (Get-Date).AddHours(-{float(hours):.2f}) }} |
    Select-Object @{{n='Time';e={{$_.TimeCreated.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')}}}}, Id, Level,
      ProviderName, LogName, @{{n='Message';e={{ if ($_.Message) {{ $_.Message.Substring(0, [Math]::Min(600, $_.Message.Length)) }} }}}})
}} catch {{
  if ($_.FullyQualifiedErrorId -notmatch 'NoMatchingEventsFound') {{ $err = $_.Exception.Message }}
}}
[ordered]@{{ events = $out; error = $err }} | ConvertTo-Json -Depth 3 -Compress
"""


def powershell_args(text: str) -> list[str]:
    prefix = "$ProgressPreference='SilentlyContinue';[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding $false;"
    enc = base64.b64encode((prefix + text).encode("utf-16-le")).decode("ascii")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc]


def options(v: dict) -> dict:
    log = v.get("log") or SYSTEM
    if log not in LOGS:
        fail("Choose which log to read.")
    level = v.get("level") or ERRORS
    if level not in LEVELS:
        fail("Choose which kinds of events to show.")
    days = number(str(v.get("days") or "").strip() or "7", "Look back (days)", minimum=0.1, maximum=90)
    most = int(number(str(v.get("max") or "").strip() or "500", "Most events to read", integer=True,
                      minimum=10, maximum=5000))
    search = " ".join(str(v.get("search") or "").split()).lower()
    if len(search) > MAX_SEARCH:
        fail(f"The search text is too long (at most {MAX_SEARCH} characters).")
    return {"logs": [SYSTEM, APPLICATION] if log == BOTH else [log], "levels": [1, 2] + ([3] if level == WARNINGS else []),
            "days": days, "max": most, "search": search, "group": bool(v.get("group"))}


def parse_time(s) -> datetime | None:
    """'2026-12-16T15:04:05Z' (or with up to 7 decimals) as an aware UTC time; None when unreadable."""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,7})?Z?", str(s or "").strip())
    if not m:
        return None
    try:
        return datetime(*map(int, m.groups()), tzinfo=timezone.utc)
    except ValueError:
        return None


def explain(provider: str, event_id: int) -> str:
    p = re.sub(r"^microsoft-windows-", "", provider.strip().lower())
    if p == "whea-logger":
        return WHEA
    return EXPLAIN.get((p, event_id), "")


def load(text: str) -> list[dict]:
    t = (text or "").strip().lstrip("\ufeff")
    if not t:
        fail("Windows returned nothing from the event log. PowerShell may be blocked on this PC.")
    try:
        data = json.loads(t)
    except ValueError:
        fail("Windows returned event log data this app could not read: " + " ".join(t.split())[:160])
    if not isinstance(data, dict):
        fail("Windows returned event log data this app could not read.")
    if str(data.get("error") or "").strip():
        fail("Windows could not read the event log: " + " ".join(str(data["error"]).split())[:240])
    ev = data.get("events")
    ev = [ev] if isinstance(ev, dict) else ev if isinstance(ev, list) else []
    return [e for e in ev if isinstance(e, dict)]


def ago(delta: timedelta) -> str:
    mins = max(0, int(delta.total_seconds() // 60))
    if mins < 60:
        return f"{mins} min ago"
    if mins < 2880:
        return f"{mins // 60} h ago"
    return f"{mins // 1440} days ago"


def build(events: list[dict], o: dict, now: datetime, tz: tzinfo) -> Result:
    """now: an aware time; tz: the PC's time zone for showing times."""
    since = now - timedelta(days=o["days"])
    rows_src = []
    for e in events:
        t = parse_time(e.get("Time"))
        eid = e.get("Id")
        lvl = e.get("Level")
        if t is None or not isinstance(eid, int) or isinstance(eid, bool) or lvl not in o["levels"]:
            continue
        if t < since:
            continue
        prov = " ".join(str(e.get("ProviderName") or "?").split())
        msg = " ".join(str(e.get("Message") or "").split())
        note = explain(prov, eid)
        text = f"{prov} {eid} {msg} {note}".lower()
        if o["search"] and o["search"] not in text:
            continue
        rows_src.append({"t": t, "id": eid, "level": LEVEL_NAMES[lvl], "prov": prov, "log": str(e.get("LogName") or ""),
                         "msg": msg[:300] or "(Windows has no message text for this event)", "note": note})
    rows_src.sort(key=lambda r: r["t"], reverse=True)
    short = lambda p: re.sub(r"^Microsoft-Windows-", "", p)
    if o["group"]:
        groups: dict[tuple, dict] = {}
        for r in rows_src:
            g = groups.setdefault((r["prov"].lower(), r["id"]), dict(r, count=0, first=r["t"]))
            g["count"] += 1
            g["first"] = min(g["first"], r["t"])
        ordered = sorted(groups.values(), key=lambda g: (-g["count"], -g["t"].timestamp()))
        rows = [[str(g["count"]), g["t"].astimezone(tz).strftime("%Y-%m-%d %H:%M"), g["level"], short(g["prov"]),
                 str(g["id"]), g["note"] or g["msg"]] for g in ordered]
        columns = ["Times", "Latest", "Level", "Source", "Event ID", "What it means / message"]
    else:
        rows = [[r["t"].astimezone(tz).strftime("%Y-%m-%d %H:%M"), r["level"], short(r["prov"]), str(r["id"]), r["log"],
                 (r["note"] + " " if r["note"] else "") + "Windows: " + r["msg"]] for r in rows_src]
        columns = ["Time", "Level", "Source", "Event ID", "Log", "What it means / message"]
    counts = Counter(r["level"] for r in rows_src)
    shutdowns = sum(1 for r in rows_src if (short(r["prov"]).lower(), r["id"]) in (("kernel-power", 41), ("eventlog", 6008)))
    crashes = sum(1 for r in rows_src if r["id"] == 1001 and short(r["prov"]).lower() in ("wer-systemerrorreporting", "bugcheck"))
    disk = sum(1 for r in rows_src if short(r["prov"]).lower() in ("disk", "ntfs") and r["note"])
    top = Counter((short(r["prov"]), r["id"]) for r in rows_src).most_common(1)
    days_txt = f"{o['days']:g} day{'s' if o['days'] != 1 else ''}"
    items = [("Events", f"{len(rows_src)} in the last {days_txt}"),
             ("Critical / errors / warnings", f"{counts['Critical']} / {counts['Error']} / {counts['Warning']}"),
             ("Unexpected shutdowns", str(shutdowns)), ("Blue-screen crashes", str(crashes)),
             ("Disk warnings", str(disk)),
             ("Most frequent", f"{top[0][0][0]} {top[0][0][1]} ({top[0][1]} times)" if top else "—"),
             ("Latest", f"{ago(now - rows_src[0]['t'])}" if rows_src else "—")]
    note = ("Many errors are harmless one-offs; look for ones that repeat, and for disk, shutdown and crash events. "
            "Times are in this PC's time zone.")
    if len(events) >= o["max"]:
        note += f" Only the newest {o['max']} events were read; raise 'Most events to read' to see more."
    if not rows_src:
        note = "No matching events: good news. " + note
    return Result(items=items, columns=columns, rows=rows, note=note)


def run(v: dict, runner, now: datetime, tz: tzinfo) -> Result:
    o = options(v)
    code, out, err = runner(powershell_args(script(o["logs"], o["levels"], o["days"] * 24, o["max"])))
    if code != 0 and not (out or "").strip():
        fail("PowerShell could not read the event log. " + " ".join(str(err or "").split())[:200])
    return build(load(out), o, now, tz)
