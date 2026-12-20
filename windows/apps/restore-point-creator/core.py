"""Restore Point Creator core: list this PC's System Restore points and make a new one with your own description.

Windows PowerShell 5.1 does the work (built here as an argument list; the script goes in -EncodedCommand, so
nothing typed is ever parsed by cmd.exe or the command line):
  Get-ComputerRestorePoint | Select-Object ... | ConvertTo-Json     the list
  Checkpoint-Computer -Description '...' -RestorePointType 'MODIFY_SETTINGS'   a new point
Making a point needs administrator rights and System Protection turned on for the system drive. Windows also
skips a new point when one was made in the last 24 hours (1440 minutes), unless the registry value
HKLM\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\SystemRestore\\SystemRestorePointCreationFrequency
(minutes) says otherwise; the app compares the list before and after to tell whether a point was really made.
This app never deletes restore points.
"""
from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from smallapps_win.spec import Result, fail

LIST, CREATE = "List restore points", "Create a restore point"
ACTIONS = [LIST, CREATE]

# What Checkpoint-Computer accepts (-RestorePointType), with plain labels.
CREATE_TYPES = {
    "Settings change (MODIFY_SETTINGS)": "MODIFY_SETTINGS",
    "Before installing a program (APPLICATION_INSTALL)": "APPLICATION_INSTALL",
    "Before removing a program (APPLICATION_UNINSTALL)": "APPLICATION_UNINSTALL",
    "Before installing a driver (DEVICE_DRIVER_INSTALL)": "DEVICE_DRIVER_INSTALL",
}
TYPE_LABELS = list(CREATE_TYPES)

# RestorePointType numbers as Windows stores them (SRRestorePtAPI.h).
TYPE_NAMES = {
    0: "Program installed (APPLICATION_INSTALL)",
    1: "Program removed (APPLICATION_UNINSTALL)",
    6: "Before a restore (RESTORE)",
    7: "Automatic / scheduled (CHECKPOINT)",
    10: "Driver installed (DEVICE_DRIVER_INSTALL)",
    12: "Settings change (MODIFY_SETTINGS)",
    13: "Cancelled change (CANCELLED_OPERATION)",
}

DEFAULT_FREQUENCY = 1440           # minutes: Windows' own 24-hour rule when the registry value is absent
MAX_DESCRIPTION = 200
SINGLE_QUOTES = "'\u2018\u2019\u201a\u201b"     # PowerShell treats all of these as single quotes

PS_HEAD = ("[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $ProgressPreference = 'SilentlyContinue'; "
           "$ErrorActionPreference = 'Stop'; ")
LIST_SCRIPT = (PS_HEAD + "$p = @(Get-ComputerRestorePoint | Select-Object SequenceNumber, Description, CreationTime, "
               "RestorePointType, EventType); ConvertTo-Json -InputObject $p -Depth 2 -Compress")


@dataclass
class Point:
    seq: int
    description: str
    created: datetime | None    # aware (from Windows' own time stamps) or naive (a local-time text)
    unclear: bool               # day and month could be either way round in a localised date
    raw_time: str
    kind: str


@dataclass
class Status:
    admin: bool
    protection: bool | None     # None: Windows did not say
    policy_off: bool            # System Restore turned off by group policy
    frequency: int              # minutes between new points; 0 = no limit


# ---------------------------------------------------------------- commands

def ps_quote(text: str) -> str:
    """A PowerShell single-quoted string: nothing inside ($, backtick, double quotes) is expanded; every kind of
    single quote PowerShell recognises is doubled."""
    out = []
    for ch in str(text):
        out.append(ch + ch if ch in SINGLE_QUOTES else ch)
    return "'" + "".join(out) + "'"


def powershell_args(script: str, exe: str = "powershell.exe") -> list[str]:
    """Argument list for subprocess (never a shell). The script is UTF-16 base64, so quotes survive intact."""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded]


def check_description(text) -> str:
    d = " ".join(str(text or "").split())
    if not d:
        fail("Type a description for the restore point, e.g. Before installing printer driver.")
    if len(d) > MAX_DESCRIPTION:
        fail(f"Keep the description to {MAX_DESCRIPTION} characters or fewer (it has {len(d)}).")
    if any(ord(c) < 32 or ord(c) == 127 for c in d):
        fail("The description has a control character in it; type plain text.")
    return d


def point_type(label) -> str:
    if label not in CREATE_TYPES:
        fail("Choose what kind of change this restore point is for.")
    return CREATE_TYPES[label]


def create_script(description: str, kind: str) -> str:
    if kind not in CREATE_TYPES.values():
        fail("Unknown restore point type.")
    return (PS_HEAD + f"Checkpoint-Computer -Description {ps_quote(check_description(description))} "
            f"-RestorePointType '{kind}' 3>&1")


# ---------------------------------------------------------------- reading what Windows says

_DMTF = re.compile(r"(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(?:\.(\d{1,6}))?([+-])(\d{3})")
_MSDATE = re.compile(r"/Date\((-?\d{1,15})(?:[+-]\d{4})?\)/")
_ISO = re.compile(r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?)(\.\d+)?(Z|[+-]\d{2}:?\d{2})?")
_LOCAL = re.compile(r"(\d{1,4})([./-])(\d{1,2})\2(\d{2,4}),?\s+(\d{1,2}):(\d{2})(?::(\d{2}))?\s*"
                    r"(am|pm|a\.m\.|p\.m\.)?", re.I)
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def parse_time(value) -> tuple[datetime | None, bool]:
    """(time, day/month unclear) from any form Windows writes: WMI '20261218093005.123456-000', ConvertTo-Json's
    '/Date(ms)/', ISO 8601, or a localised text such as '18.12.2026 14:30:05' or '18/12/2026 2:30 PM'.
    Unreadable -> (None, False); never raises."""
    s = str(value or "").strip().translate(_DIGITS)
    try:
        m = _DMTF.fullmatch(s)
        if m:
            y, mo, d, h, mi, se = (int(x) for x in m.groups()[:6])
            us = int((m.group(7) or "0").ljust(6, "0"))
            off = int(m.group(9)) * (1 if m.group(8) == "+" else -1)
            if abs(off) > 14 * 60:
                return None, False
            return datetime(y, mo, d, h, mi, se, us, tzinfo=timezone(timedelta(minutes=off))), False
        m = _MSDATE.fullmatch(s.replace("\\/", "/"))
        if m:
            return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=int(m.group(1))), False
        m = _ISO.fullmatch(s)
        if m:
            frac = "." + m.group(2)[1:7].ljust(6, "0") if m.group(2) else ""
            tz = m.group(3) or ""
            if tz == "Z":
                tz = "+00:00"
            elif tz and ":" not in tz:
                tz = tz[:3] + ":" + tz[3:]
            return datetime.fromisoformat(m.group(1).replace(" ", "T") + frac + tz), False
        m = _LOCAL.fullmatch(s)
        if m:
            a, sep, b, c, h, mi, se, ampm = m.groups()
            a, b, c, h, mi = int(a), int(b), int(c), int(h), int(mi)
            unclear = False
            if len(m.group(1)) == 4:                  # 2026/12/18
                y, mo, d = a, b, c
            else:
                y = c + 2000 if c < 100 else c
                if sep == "." or a > 12:              # dotted dates are always day first
                    d, mo = a, b
                elif b > 12:                          # 12/18/2026: month first
                    mo, d = a, b
                else:                                 # 04/03/2026: day first, as in Pakistan, but say so
                    d, mo, unclear = a, b, a != b
            if ampm:
                if not 1 <= h <= 12:
                    return None, False
                h = h % 12 + (12 if ampm.lower().startswith("p") else 0)
            return datetime(y, mo, d, h, mi, int(se or 0)), unclear
    except (ValueError, OverflowError):
        return None, False
    return None, False


def _unwrap(x):
    """Windows PowerShell 5.1 sometimes writes an array as {"value": [...], "Count": n}."""
    return x["value"] if isinstance(x, dict) and "value" in x and "Count" in x else x


def kind_name(value) -> str:
    if isinstance(value, bool):
        return "unknown"
    if isinstance(value, int):
        return TYPE_NAMES.get(value, f"Other (type {value})")
    s = str(value or "").strip()
    if s.isdigit():
        return kind_name(int(s))
    named = {v.split("(")[-1].rstrip(")"): v for v in TYPE_NAMES.values()}
    return named.get(s.upper(), s or "unknown")


def parse_points(text: str) -> list[Point]:
    """Restore points from ConvertTo-Json (one object, an array, or nothing), oldest first."""
    t = str(text or "").strip().lstrip("\ufeff")
    if not t or t == "null":
        return []
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave an unreadable list of restore points. Try again.")
    data = _unwrap(data)
    data = [data] if isinstance(data, dict) else data if isinstance(data, list) else []
    out = []
    for d in data:
        if not isinstance(d, dict):
            continue
        seq = d.get("SequenceNumber")
        if isinstance(seq, str) and seq.strip().isdigit():
            seq = int(seq)
        if not isinstance(seq, int) or isinstance(seq, bool):
            continue
        raw = d.get("CreationTime")
        if isinstance(raw, dict):                     # a DateTime object written with its parts
            raw = raw.get("DateTime") or raw.get("value") or ""
        when, unclear = parse_time(raw)
        out.append(Point(seq, " ".join(str(d.get("Description") or "").split()) or "(no description)",
                         when, unclear, str(raw or ""), kind_name(d.get("RestorePointType"))))
    return sorted(out, key=lambda p: p.seq)


def make_status(admin: bool, session_interval=None, frequency=None, disable_sr=None) -> Status:
    """From the registry: RPSessionInterval (0 = System Protection off on every drive), the creation frequency
    in minutes, and the DisableSR group policy (1 = turned off by policy)."""
    def as_int(x):
        try:
            return int(x)
        except (TypeError, ValueError):
            return None
    si, fr, ds = as_int(session_interval), as_int(frequency), as_int(disable_sr)
    protection = None if si is None else si != 0
    if fr is None or fr < 0:
        fr = DEFAULT_FREQUENCY
    return Status(bool(admin), protection, ds == 1, fr)


def friendly_error(text: str, doing: str = "make the restore point") -> str:
    low = " ".join(str(text or "").lower().split())
    if "access denied" in low or "access is denied" in low or "0x80070005" in low or "permissiondenied" in low:
        return ("Windows refused: restore points need administrator rights. Close the app, right-click it, choose "
                "'Run as administrator' and try again.")
    if "disabled" in low or "no enabled devices" in low or "0x80070422" in low:
        return ("System Restore is turned off on this PC. Turn it on in Control Panel > System > System Protection: "
                "pick the system drive (usually C:), Configure, 'Turn on system protection', and give it some space.")
    if "already been created within the past" in low:
        return "Windows skipped it: a restore point was already made recently (see the 24-hour rule below)."
    msg = " ".join(str(text or "").split())[:300]
    return f"Windows could not {doing}. {msg}".strip()


# ---------------------------------------------------------------- showing it

def local(dt: datetime | None, offset: timedelta) -> datetime | None:
    """A time on this PC's clock (naive). Aware times are moved to the PC's UTC offset; naive ones are already
    local."""
    if dt is None:
        return None
    return dt.astimezone(timezone(offset)).replace(tzinfo=None) if dt.tzinfo else dt


def show_time(p: Point, offset: timedelta) -> str:
    t = local(p.created, offset)
    if t is None:
        return f"unreadable ({p.raw_time[:40]})" if p.raw_time else "unknown"
    s = t.strftime("%Y-%m-%d %H:%M")
    return s + f" (day/month order unclear: {p.raw_time})" if p.unclear else s


def age(then: datetime | None, now: datetime, offset: timedelta) -> timedelta | None:
    t = local(then, offset)
    return None if t is None else local(now, offset) - t


def show_age(delta: timedelta | None) -> str:
    if delta is None:
        return "?"
    secs = int(delta.total_seconds())
    if secs < -300:
        return "in the future (check the PC clock)"
    secs = max(secs, 0)
    if secs < 3600:
        return f"{secs // 60} min ago"
    if secs < 48 * 3600:
        h = (secs + 1800) // 3600            # nearest hour: 5 h 59 min reads "6 hours ago"
        return f"{h} hour{'s' if h != 1 else ''} ago"
    d = secs // 86400
    return f"{d} days ago"


def newest(points: list[Point]) -> Point | None:
    dated = [p for p in points if p.created is not None]
    return dated[-1] if dated else (points[-1] if points else None)


def skip_reason(points: list[Point], status: Status, now: datetime, offset: timedelta) -> str | None:
    """Why Windows will probably skip a new point (the frequency rule), or None."""
    p = newest(points)
    if p is None or status.frequency == 0:
        return None
    a = age(p.created, now, offset)
    if a is None or a.total_seconds() < -300 or a >= timedelta(minutes=status.frequency):
        return None
    t = local(p.created, offset) + timedelta(minutes=status.frequency)
    rule = ("once every 24 hours" if status.frequency == DEFAULT_FREQUENCY
            else f"once every {status.frequency} minutes (SystemRestorePointCreationFrequency)")
    return (f"The newest restore point (\"{p.description}\") was made {show_age(a)}. Windows makes a new one "
            f"only {rule}, so it will probably skip this one; the next is allowed after "
            f"{t.strftime('%Y-%m-%d %H:%M')}.")


COLUMNS = ["No.", "Created", "Age", "Type", "Description"]


def table(points: list[Point], now: datetime, offset: timedelta) -> list[list]:
    return [[p.seq, show_time(p, offset), show_age(age(p.created, now, offset)), p.kind, p.description]
            for p in reversed(points)]          # newest first


def blockers(status: Status) -> list[str]:
    out = []
    if status.policy_off:
        out.append("System Restore is turned off by a group policy on this PC (DisableSR); only the person who "
                   "manages the PC can turn it back on.")
    if status.protection is False:
        out.append("System Protection is turned off. Turn it on in Control Panel > System > System Protection: pick "
                   "the system drive (usually C:), Configure, 'Turn on system protection', give it a few GB, OK.")
    if not status.admin:
        out.append("Making a restore point needs administrator rights. Close the app, right-click it, choose "
                   "'Run as administrator' and try again.")
    return out


def describe(description: str, kind: str, script: str, warn: str | None) -> str:
    text = (f"Make a System Restore point named \"{description}\" ({kind})?\n\nWindows PowerShell will run:\n{script}"
            "\n\nThis can take a minute or two. Nothing is deleted.")
    return text + ("\n\nNote: " + warn if warn else "")


# ---------------------------------------------------------------- the app

def run(v: dict, tools, now: datetime, offset: timedelta) -> Result:
    """tools: status() -> Status, list_json() -> (exit code, text), powershell(args) -> (exit code, text).
    now: an aware time; offset: this PC's UTC offset (both passed in, so results are repeatable)."""
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone(offset))
    if action == CREATE:
        description = check_description(v.get("description"))     # check what was typed first
        kind = point_type(v.get("point_type"))
        script = create_script(description, kind)
    status = tools.status()
    code, listed = tools.list_json()
    try:
        before = parse_points(listed) if code == 0 else None
    except Exception:  # noqa: BLE001 - an unreadable list is reported below, never a crash
        before = None
    if action == CREATE and v.get("dry_run"):
        warn = skip_reason(before or [], status, now, offset)
        notes = blockers(status) + ([warn] if warn else [])
        return Result(items=[("Description", description), ("Type", kind),
                             ("Administrator rights", "yes" if status.admin else "no"),
                             ("Changed", "nothing (dry run)")],
                      text="Windows PowerShell would run (passed with -EncodedCommand):\n" + script,
                      note=" ".join(notes) or "Ready: untick 'Only show what would be done' to make it.")
    if action == LIST and before is None:
        fail(friendly_error(listed, "list the restore points") if code != 0 else "Windows gave an unreadable list of restore points. Try again.")
    if action == LIST:
        n = newest(before)
        items = [("Restore points", str(len(before))),
                 ("Newest", f"{show_time(n, offset)} ({show_age(age(n.created, now, offset))})" if n else "none"),
                 ("Oldest", show_time(before[0], offset) if before else "none"),
                 ("New point allowed", "not known" if n and n.created is None else
                  "now" if not skip_reason(before, status, now, offset) else
                  "after " + (local(n.created, offset) + timedelta(minutes=status.frequency)).strftime("%Y-%m-%d %H:%M")),
                 ("System Protection", {True: "on", False: "off", None: "not known"}[status.protection])]
        if not before:
            note = ("No restore points. Either none has been made yet or System Protection is off. "
                    + ("Windows may list them only to administrators: right-click the app and choose 'Run as "
                       "administrator' to be sure. " if not status.admin else "")
                    + " ".join(b for b in blockers(status) if "administrator rights" not in b))
        else:
            note = ("Newest first. To go back to one, run rstrui.exe (System Restore). This app never deletes "
                    "restore points; Windows removes the oldest by itself when their space fills up.")
        return Result(items=items, columns=COLUMNS, rows=table(before, now, offset), note=note.strip())

    stop = blockers(status)
    if stop:
        return Result(items=[("Restore point created", "no"), ("Why", stop[0].split(".")[0])],
                      text="What would have run:\n" + script, note=" ".join(stop))
    code, out = tools.powershell(powershell_args(script))
    if code != 0:
        fail(friendly_error(out))
    code, listed = tools.list_json()
    if code != 0:
        fail("Windows ran the command, but the list of restore points could not be read afterwards to check it. "
             "Choose 'List restore points' to look.")
    after = parse_points(listed)
    # making a point can take minutes; never call the new point "in the future"
    now = max([now] + [p.created for p in after if p.created is not None and p.created.tzinfo])
    old = {p.seq for p in (before or [])}
    new = [p for p in after if p.seq not in old] if before is not None else []
    if new:
        p = new[-1]
        return Result(items=[("Restore point created", "yes"), ("Number", str(p.seq)),
                             ("Created", show_time(p, offset)), ("Type", p.kind), ("Description", p.description)],
                      columns=COLUMNS, rows=table(after, now, offset),
                      note="Done. To go back to this point later, run rstrui.exe (System Restore).")
    if before is None:
        why = "Windows reported no error, but the list of restore points could not be read to check it."
    else:
        why = (skip_reason(before, status, now, offset)
               or ("Windows skipped it because a restore point was made recently (its 24-hour rule)."
                   if "within the past" in out.lower() else
                   "Windows reported no error but no new restore point appeared. Check that System Protection is "
                   "on for the system drive and that it has disk space set aside."))
    return Result(items=[("Restore point created", "no"), ("Restore points", str(len(after)))],
                  columns=COLUMNS, rows=table(after, now, offset),
                  text=" ".join(out.split())[:500] or None,
                  note=why + " To allow more often, an administrator can set the DWORD "
                             "SystemRestorePointCreationFrequency (minutes, 0 = no limit) under HKLM\\SOFTWARE\\"
                             "Microsoft\\Windows NT\\CurrentVersion\\SystemRestore.")
