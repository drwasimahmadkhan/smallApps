"""Startup Apps Manager core: list the programs that start with Windows and switch them on or off.

It reads the same places Task Manager's Startup tab reads:
  HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run                     (this user)
  HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run                     (all users)
  HKLM\\SOFTWARE\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Run        (all users, 32-bit programs)
  the Startup folders of this user and of all users (shortcuts)
and switches items on or off the way Task Manager does: it writes a 12-byte value under
  ...\\CurrentVersion\\Explorer\\StartupApproved\\Run | Run32 | StartupFolder
whose first byte is 02 (enabled) or 03 (disabled), followed by 3 zero bytes and, when disabled, the time it
was disabled as a Windows FILETIME (100-nanosecond steps since 1 January 1601, UTC). Nothing is deleted:
an item switched off stays listed and can be switched on again. Items of all users need administrator
rights. Scheduled tasks and services that start with Windows are not covered (use Task Scheduler or a
service manager for those).
"""
from __future__ import annotations

import ntpath
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from smallapps_win.spec import Result, fail, number

LIST, DISABLE, ENABLE = "List startup programs", "Disable (do not start with Windows)", "Enable (start with Windows)"
ACTIONS = [LIST, DISABLE, ENABLE]
SHOW_ALL, SHOW_ON, SHOW_OFF = "All", "Enabled only", "Disabled only"
SHOWS = [SHOW_ALL, SHOW_ON, SHOW_OFF]
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"
# (label, hive, key or folder kind, StartupApproved subkey)
LOCATIONS = [
    ("This user", "HKCU", r"Software\Microsoft\Windows\CurrentVersion\Run", "Run"),
    ("All users", "HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", "Run"),
    ("All users (32-bit)", "HKLM", r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", "Run32"),
    ("This user's Startup folder", "HKCU", "folder:user", "StartupFolder"),
    ("All users' Startup folder", "HKLM", "folder:common", "StartupFolder"),
]
EPOCH_AS_FILETIME = 116444736000000000   # 1970-01-01 00:00 UTC in FILETIME units
MAX_NAME = 260


@dataclass
class Entry:
    where: str
    hive: str
    source: str         # registry key path, or "folder:user" / "folder:common"
    approved: str       # Run, Run32 or StartupFolder
    name: str           # registry value name, or the shortcut's file name
    command: str        # what runs: the command line, or the shortcut's full path
    state: bytes | None = None

    @property
    def enabled(self) -> bool:
        return is_enabled(self.state)

    @property
    def approved_key(self) -> str:
        return APPROVED + "\\" + self.approved


def is_enabled(state: bytes | None) -> bool:
    """No StartupApproved value, or an even first byte (02, 06), means enabled; odd (03, 07) means disabled."""
    return not state or state[0] % 2 == 0


def filetime_to_datetime(ft: int) -> datetime | None:
    if ft <= 0:
        return None
    try:
        return datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=ft // 10)
    except OverflowError:
        return None


def datetime_to_filetime(dt: datetime) -> int:
    if dt.tzinfo is None:
        fail("A time zone is needed to write the date an item was disabled.")
    delta = dt.astimezone(timezone.utc) - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return EPOCH_AS_FILETIME + (delta.days * 86400 + delta.seconds) * 10_000_000 + delta.microseconds * 10


def disabled_since(state: bytes | None) -> datetime | None:
    if is_enabled(state) or len(state) < 12:
        return None
    return filetime_to_datetime(int.from_bytes(state[4:12], "little"))


def disabled_value(now_utc: datetime) -> bytes:
    return b"\x03\x00\x00\x00" + datetime_to_filetime(now_utc).to_bytes(8, "little")


def enabled_value() -> bytes:
    return b"\x02" + b"\x00" * 11


def expand(text: str, env: dict) -> str:
    """%VAR% expanded from env (names compared without case, as Windows does); unknown ones stay as typed."""
    low = {k.upper(): v for k, v in env.items()}
    return re.sub(r"%([^%]+)%", lambda m: low.get(m[1].upper(), m[0]), text)


def program_path(command: str, env: dict | None = None) -> str:
    """The program a startup command runs: '"C:\\A B\\x.exe" /min' -> 'C:\\A B\\x.exe';
    'C:\\Tools\\app.exe -q' -> 'C:\\Tools\\app.exe'; '%windir%\\x.exe' expanded."""
    c = expand(str(command or "").strip(), env or {})
    if c.startswith('"'):
        end = c.find('"', 1)
        return c[1:end] if end > 0 else c[1:]
    m = re.match(r"(.+?\.(?:exe|com|bat|cmd|lnk|vbs|js|ps1))(?=\s|$|,)", c, re.I)
    return m[1] if m else c.split(" ")[0]


def state_text(e: Entry, offset: timezone | None = None) -> str:
    if e.enabled:
        return "Enabled"
    since = disabled_since(e.state)
    return f"Disabled since {since.astimezone(offset).strftime('%d %b %Y %H:%M')}" if since and offset else "Disabled"


def ordered(entries: list[Entry]) -> list[Entry]:
    order = {loc[0]: i for i, loc in enumerate(LOCATIONS)}
    return sorted(entries, key=lambda e: (order.get(e.where, 99), e.name.lower()))


def pick(entries: list[Entry], typed) -> Entry:
    """An item by its number in the list or its exact name (not case sensitive)."""
    t = " ".join(str(typed or "").split())
    if not t:
        fail("Type the startup item: its number in the list or its exact name. Use 'List startup programs' first.")
    if len(t) > MAX_NAME:
        fail("That name is too long to be a startup item.")
    items = ordered(entries)
    if not items:
        fail("There are no startup programs to change.")
    if t.isdigit():
        n = int(number(t, "Item number", integer=True, minimum=1, maximum=len(items)))
        return items[n - 1]
    hits = [e for e in items if e.name.lower() == t.lower()]
    if len(hits) == 1:
        return hits[0]
    if hits:
        nums = ", ".join(f"{items.index(e) + 1} ({e.where})" for e in hits)
        fail(f"\"{t}\" is listed more than once: {nums}. Type the number of the one you mean.")
    part = [f"{items.index(e) + 1}. {e.name}" for e in items if t.lower() in e.name.lower()]
    hint = f" Did you mean: {'; '.join(part[:5])}?" if part else " Use 'List startup programs' to see the names."
    fail(f"There is no startup item called \"{t}\".{hint}")


def change(entry: Entry, enable: bool, now_utc: datetime) -> tuple[str, str, str, bytes]:
    """(hive, key, value name, data) to write."""
    return entry.hive, entry.approved_key, entry.name, enabled_value() if enable else disabled_value(now_utc)


def describe(entry: Entry, enable: bool) -> str:
    verb = "Enable" if enable else "Disable"
    admin = "\n\nThis item is for all users, so administrator rights are needed." if entry.hive == "HKLM" else ""
    return (f"{verb} \"{entry.name}\" ({entry.where})?\n\nIt runs: {entry.command}\n\n"
            f"{'It will start' if enable else 'It will not start'} the next time you sign in. Nothing is deleted; "
            f"you can switch it back here or in Task Manager.{admin}")


def table(entries: list[Entry], show: str, exists, env: dict, offset) -> list[list]:
    rows = []
    for i, e in enumerate(ordered(entries), 1):
        if show == SHOW_ON and not e.enabled or show == SHOW_OFF and e.enabled:
            continue
        path = program_path(e.command, env) if not e.source.startswith("folder:") else e.command
        found = "yes" if exists(path) else ("no: leftover entry" if ntpath.isabs(path) else "not checked")
        rows.append([i, e.name, state_text(e, offset), e.where, e.command, found])
    return rows


def run(v: dict, tools, now_utc: datetime) -> Result:
    """tools: entries() -> [Entry], write(hive, key, name, data), exists(path) -> bool, env (dict),
    offset (local time zone for display)."""
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    show = v.get("show") or SHOW_ALL
    if show not in SHOWS:
        fail("Choose which items to show.")
    entries = tools.entries()
    if action != LIST:
        e = pick(entries, v.get("item"))
        enable = action == ENABLE
        hive, key, name, data = change(e, enable, now_utc)
        before = state_text(e, tools.offset)
        if e.enabled == enable:
            done = f"already {'enabled' if enable else 'disabled'}; nothing changed"
        elif v.get("dry_run"):
            done = f"dry run: would write {data.hex(' ')} to {hive}\\{key}\\{name}"
        else:
            tools.write(hive, key, name, data)
            entries = tools.entries()
            e = next((x for x in entries if (x.where, x.name) == (e.where, e.name)), e)
            done = "enabled" if e.enabled else "disabled"
        items = [("Item", f"{e.name} ({e.where})"), ("Before", before), ("Now", state_text(e, tools.offset)),
                 ("Done", done)]
        return Result(items=items, note="Changes take effect the next time you sign in to Windows.")
    rows = table(entries, show, tools.exists, tools.env, tools.offset)
    on = sum(e.enabled for e in entries)
    leftovers = sum(r[5].startswith("no") for r in rows)
    items = [("Startup programs", str(len(entries))), ("Enabled", str(on)), ("Disabled", str(len(entries) - on))]
    if leftovers:
        items.append(("Program missing", f"{leftovers} (left behind by uninstalled programs)"))
    return Result(items=items, columns=["No.", "Name", "State", "Where", "Command", "Program found"], rows=rows,
                  note="To change one, choose Disable or Enable and type its number or name. Fewer startup programs "
                       "make Windows start faster; keep security software and drivers' helpers enabled.")
