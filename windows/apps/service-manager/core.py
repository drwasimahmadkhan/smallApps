"""Service Manager core: list Windows services, start, stop or restart one, and change how it starts.

Windows' own tools do the work:
  PowerShell Get-CimInstance Win32_Service      the list (name, display name, state, start type, PID)
  sc.exe GetDisplayName / GetKeyName NAME        find a service by its short name or its display name
  sc.exe query NAME / sc.exe qc NAME             its state and start type, read by Windows' fixed codes
                                                 (4 RUNNING, 1 STOPPED; 2 AUTO_START, 3 DEMAND_START...)
  sc.exe start | stop NAME                       start or stop it
  sc.exe config NAME start= auto|delayed-auto|demand|disabled
Changing a service needs administrator rights; sc.exe's error codes are turned into plain advice.
Core Windows services that keep the PC running are never stopped or disabled by this app.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from smallapps_win.spec import Result, fail

LIST, START, STOP, RESTART, SET = "List services", "Start", "Stop", "Restart", "Set start type"
ACTIONS = [LIST, START, STOP, RESTART, SET]
CHANGES = [START, STOP, RESTART, SET]
SHOW_ALL, SHOW_RUNNING, SHOW_STOPPED, SHOW_AUTO_STOPPED = ("All", "Running", "Stopped",
                                                           "Automatic but not running")
SHOWS = [SHOW_ALL, SHOW_RUNNING, SHOW_STOPPED, SHOW_AUTO_STOPPED]
START_TYPES = {"Automatic": "auto", "Automatic (delayed start)": "delayed-auto", "Manual": "demand",
               "Disabled": "disabled"}
STATES = {1: "Stopped", 2: "Starting", 3: "Stopping", 4: "Running", 5: "Resuming", 6: "Pausing", 7: "Paused"}
STATE_WORDS = {"STOPPED": 1, "START_PENDING": 2, "STOP_PENDING": 3, "RUNNING": 4, "CONTINUE_PENDING": 5,
               "PAUSE_PENDING": 6, "PAUSED": 7}
START_CODES = {0: "Boot", 1: "System", 2: "Automatic", 3: "Manual", 4: "Disabled"}
# Stopping or disabling these breaks Windows itself (sign-in, networking, the desktop, updates of the list).
PROTECTED = {n.lower() for n in ("RpcSs", "RpcEptMapper", "DcomLaunch", "LSM", "SamSs", "PlugPlay", "Power",
                                 "ProfSvc", "Winmgmt", "EventLog", "BrokerInfrastructure", "SystemEventsBroker",
                                 "CoreMessagingRegistrar", "gpsvc", "Schedule", "UserManager", "StateRepository",
                                 "AudioEndpointBuilder", "Dhcp", "Dnscache", "nsi", "LanmanWorkstation")}
# Allowed, but the question warns: they protect the PC or keep it updated.
SECURITY = {"windefend": "Microsoft Defender Antivirus", "mpssvc": "Windows Defender Firewall",
            "bfe": "Base Filtering Engine (the firewall needs it)", "wscsvc": "Security Center",
            "securityhealthservice": "Windows Security", "wuauserv": "Windows Update",
            "sense": "Defender for Endpoint"}
MAX_NAME = 256
WAIT_SECONDS = 30
_SC_ERRORS = {
    5: "Access is denied. Close the app, right-click it and choose 'Run as administrator', then try again.",
    1051: "Other running services depend on it. Stop those first (or use Restart, which Windows may refuse "
          "for the same reason).",
    1052: "This service does not accept that request.",
    1053: "The service did not answer in time. It may still be starting or stopping; list services again.",
    1056: "It is already running.",
    1058: "It is disabled. Set its start type to Manual or Automatic first, then start it.",
    1060: "There is no service with that name.",
    1061: "The service is busy (starting or stopping) and cannot accept this now. Wait a moment.",
    1062: "It is not running.",
    1068: "A service it needs could not start. Check the services it depends on.",
    1069: "It could not sign in with its account (the password stored for it may be out of date).",
    1072: "It is marked for deletion and will be removed after a restart.",
    1077: "Windows has no record of it starting since boot.",
}


@dataclass
class Service:
    name: str
    display: str
    state: str
    start: str
    pid: int


def clean_name(value) -> str:
    t = " ".join(str(value or "").split())
    if not t:
        fail("Type the service: its name (e.g. Spooler) or display name (e.g. Print Spooler). "
             "Use 'List services' to see them.")
    if len(t) > MAX_NAME:
        fail(f"A service name has at most {MAX_NAME} characters.")
    if any(ord(c) < 32 for c in t):
        fail("A service name cannot contain control characters.")
    return t


def unwrap(x):
    """Windows PowerShell 5.1 sometimes writes an array as {"value": [...], "Count": n}; take the list out."""
    return x["value"] if isinstance(x, dict) and "value" in x and "Count" in x else x


def parse_list(text: str) -> list[Service]:
    """Services from the PowerShell list (ConvertTo-Json: one object or an array of objects)."""
    t = str(text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave an unreadable service list. Try again.")
    data = unwrap(data)
    if isinstance(data, dict):
        data = [data]
    out = []
    for d in data if isinstance(data, list) else []:
        if not isinstance(d, dict) or not d.get("Name"):
            continue
        mode = str(d.get("StartMode") or "")
        start = {"Auto": "Automatic", "Manual": "Manual", "Disabled": "Disabled", "Boot": "Boot",
                 "System": "System"}.get(mode, mode or "?")
        if start == "Automatic" and d.get("DelayedAutoStart") is True:
            start = "Automatic (delayed start)"
        pid = d.get("ProcessId")
        out.append(Service(str(d["Name"]), str(d.get("DisplayName") or d["Name"]), str(d.get("State") or "?"),
                           start, int(pid) if isinstance(pid, int) else 0))
    return out


def parse_state(text: str) -> int | None:
    """The state code from 'sc query' (any language: uses the fixed code and word, e.g. '4  RUNNING')."""
    words = "|".join(STATE_WORDS)
    m = re.search(rf"\b([1-7])\s+({words})\b", str(text or ""))
    return int(m[1]) if m else None


def parse_start_type(text: str) -> str | None:
    """'START_TYPE : 2   AUTO_START  (DELAYED)' -> 'Automatic (delayed start)'."""
    m = re.search(r"\b([0-4])\s+(BOOT_START|SYSTEM_START|AUTO_START|DEMAND_START|DISABLED)\b(.*)", str(text or ""))
    if not m:
        return None
    name = START_CODES[int(m[1])]
    return "Automatic (delayed start)" if name == "Automatic" and "DELAYED" in m[3].upper() else name


def parse_name_line(text: str) -> str | None:
    """'[SC] GetServiceKeyName SUCCESS\\nName = Spooler' -> 'Spooler' (None when sc failed)."""
    lines = [ln for ln in str(text or "").splitlines() if "=" in ln]
    if not lines:
        return None
    value = lines[-1].split("=", 1)[1].strip()
    return value or None


def friendly_error(code: int, text: str = "") -> str:
    if code in _SC_ERRORS:
        return _SC_ERRORS[code]
    msg = " ".join(str(text or "").split())[:200]
    return f"sc.exe ended with code {code}. {msg}".strip()


def filter_list(services: list[Service], show: str, search: str) -> list[Service]:
    if show not in SHOWS:
        fail("Choose which services to show.")
    q = " ".join(str(search or "").split()).lower()
    if len(q) > MAX_NAME:
        fail("The search is too long.")
    out = []
    for s in services:
        if q and q not in s.name.lower() and q not in s.display.lower():
            continue
        running = s.state == "Running"
        if show == SHOW_RUNNING and not running or show == SHOW_STOPPED and s.state != "Stopped":
            continue
        if show == SHOW_AUTO_STOPPED and not (s.start.startswith("Automatic") and not running):
            continue
        out.append(s)
    return sorted(out, key=lambda s: s.display.lower())


def list_result(services: list[Service], v: dict) -> Result:
    shown = filter_list(services, v.get("show", SHOW_ALL), v.get("search", ""))
    if not services:
        fail("Windows listed no services. This app works on Windows only.")
    rows = [[s.display, s.name, s.state, s.start, s.pid or ""] for s in shown]
    items = [("Services shown", f"{len(shown)} of {len(services)}"),
             ("Running", str(sum(s.state == "Running" for s in shown))),
             ("Stopped", str(sum(s.state == "Stopped" for s in shown))),
             ("Automatic but not running",
              str(sum(s.start.startswith("Automatic") and s.state != "Running" for s in shown)))]
    note = ("Nothing matches." if not shown else
            "To change one, choose an action and type its Name (2nd column) or display name. Many automatic "
            "services stop by themselves when they have nothing to do; that is normal.")
    return Result(items=items, columns=["Display name", "Name", "State", "Start type", "PID"], rows=rows, note=note)


def commands(action: str, name: str, start_type: str | None = None) -> list[list[str]]:
    if action == START:
        return [["sc.exe", "start", name]]
    if action == STOP:
        return [["sc.exe", "stop", name]]
    if action == RESTART:
        return [["sc.exe", "stop", name], ["sc.exe", "start", name]]
    if action == SET:
        if start_type not in START_TYPES:
            fail("Choose the start type.")
        return [["sc.exe", "config", name, "start=", START_TYPES[start_type]]]
    fail("Choose what to do.")


def check_allowed(action: str, name: str, start_type: str | None) -> None:
    low = name.lower()
    harmful = action in (STOP, RESTART) or (action == SET and start_type in ("Disabled", "Manual"))
    if low in PROTECTED and harmful:
        fail(f"{name} is a core Windows service; stopping or disabling it would break Windows, so this app "
             "does not do it.")


def describe(action: str, key: str, display: str, start_type: str | None) -> str:
    """The question asked before a change."""
    what = {START: "Start", STOP: "Stop", RESTART: "Restart"}.get(action)
    q = (f"{what} the service \"{display}\" ({key})?" if what else
         f"Set the service \"{display}\" ({key}) to start: {start_type}?")
    warn = SECURITY.get(key.lower())
    if warn and (action in (STOP, RESTART) or start_type in ("Disabled", "Manual")):
        q += f"\n\nWarning: this is {warn}. Turning it off can leave the PC unprotected or out of date."
    return q + "\n\nThis needs administrator rights. Programs that use the service may stop working."


def resolve(tools, typed: str) -> tuple[str, str]:
    """(service name, display name) from what was typed: its short name or its exact display name."""
    name = clean_name(typed)
    code, out = tools.sc(["sc.exe", "GetDisplayName", name])
    display = parse_name_line(out) if code == 0 else None
    if display:
        code, out = tools.sc(["sc.exe", "GetKeyName", display])
        key = parse_name_line(out) if code == 0 else None
        return key or name, display
    code, out = tools.sc(["sc.exe", "GetKeyName", name])
    key = parse_name_line(out) if code == 0 else None
    if key:
        code, out = tools.sc(["sc.exe", "GetDisplayName", key])
        return key, (parse_name_line(out) if code == 0 else None) or name
    fail(f"There is no service called \"{name}\". Use 'List services' and type a name from the Name column.")


def wait_for(tools, key: str, wanted: int) -> int | None:
    state = None
    for _ in range(WAIT_SECONDS):
        state = parse_state(tools.sc(["sc.exe", "query", key])[1])
        if state == wanted:
            return state
        tools.wait(1)
    return state


def run(v: dict, tools) -> Result:
    """tools: list_json() -> text, sc(args) -> (code, text), wait(seconds)."""
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    if action == LIST:
        return list_result(parse_list(tools.list_json()), v)
    start_type = v.get("start_type") if action == SET else None
    if action == SET and start_type not in START_TYPES:
        fail("Choose the start type.")
    key, display = resolve(tools, v.get("service"))
    check_allowed(action, key, start_type)
    cmds = commands(action, key, start_type)
    before_state = parse_state(tools.sc(["sc.exe", "query", key])[1])
    before_start = parse_start_type(tools.sc(["sc.exe", "qc", key])[1])
    items = [("Service", f"{display} ({key})"),
             ("Before", f"{STATES.get(before_state, '?')}, starts: {before_start or '?'}")]
    if v.get("dry_run"):
        items += [("Would run", "; ".join(" ".join(c) for c in cmds)), ("Changed", "nothing (dry run)")]
        return Result(items=items, note="Dry run: nothing was changed.")
    log = []
    for c in cmds:
        verb = c[1]
        if verb == "stop" and before_state == 1:
            log.append("it was already stopped")
            continue
        if verb == "start" and before_state == 4 and action == START:
            log.append("it was already running")
            continue
        code, out = tools.sc(c)
        if code != 0 and not (verb == "stop" and code == 1062) and not (verb == "start" and code == 1056):
            fail(f"Could not {verb} {display}: {friendly_error(code, out)}")
        if verb == "stop":
            st = wait_for(tools, key, 1)
            if st != 1:
                fail(f"{display} did not stop within {WAIT_SECONDS} seconds (now: {STATES.get(st, '?')}).")
            log.append("stopped")
        elif verb == "start":
            st = wait_for(tools, key, 4)
            log.append("started" if st == 4 else f"start requested; now {STATES.get(st, '?')}")
        else:
            log.append(f"start type set to {start_type}")
    after_state = parse_state(tools.sc(["sc.exe", "query", key])[1])
    after_start = parse_start_type(tools.sc(["sc.exe", "qc", key])[1])
    items += [("Done", ", ".join(log)), ("Now", f"{STATES.get(after_state, '?')}, starts: {after_start or '?'}")]
    note = ""
    if action == SET and start_type == "Disabled" and after_state == 4:
        note = "Disabled takes effect next time; it is still running now. Stop it too if you want it off now."
    return Result(items=items, note=note)
