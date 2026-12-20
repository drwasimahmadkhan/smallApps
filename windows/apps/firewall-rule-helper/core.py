"""Firewall Rule Helper core: block a program from the internet and the network with Windows Defender Firewall,
see the rules this app made, and remove them again.

Windows PowerShell's own firewall commands do the work. The scripts are built here; the only typed value
that goes into them is the program's path, which must be an existing .exe and is put inside a PowerShell
single-quoted string with every kind of quote doubled, so it can never run as a command.
  New-NetFirewallRule -Direction Outbound|Inbound -Program PATH -Action Block -Profile Any -Group G
  Get-NetFirewallRule -Group G  +  Get-NetFirewallApplicationFilter     the rules made by this app
  Remove-NetFirewallRule -Name ...                                       unblock
  Get-NetFirewallProfile                                                 is the firewall on?
A block rule wins over any allow rule. Rules work only while the firewall is on for the network in use.
Adding or removing rules needs administrator rights.
"""
from __future__ import annotations

import json
import ntpath
import re
from dataclasses import dataclass

from smallapps_win.spec import Result, fail

BLOCK, UNBLOCK, LIST = "Block an app", "Unblock an app (remove this app's rules for it)", "List blocked apps"
ACTIONS = [BLOCK, UNBLOCK, LIST]
BOTH, OUT, IN = "Both ways (no internet, no incoming)", "Outgoing only (stop it going online)", "Incoming only"
DIRECTIONS = {BOTH: ["Outbound", "Inbound"], OUT: ["Outbound"], IN: ["Inbound"]}
GROUP = "smallApps Firewall Rule Helper"
# Blocking these cuts off Windows itself (updates, DNS, sign-in, the network stack).
REFUSE = {"svchost.exe", "lsass.exe", "services.exe", "wininit.exe", "csrss.exe", "smss.exe", "system",
          "winlogon.exe", "spoolsv.exe"}
MAX_PATH = 1000
_QUOTES = "'\u2018\u2019\u201a\u201b"     # PowerShell treats all of these as single quotes


@dataclass
class Rule:
    name: str
    display: str
    direction: str
    action: str
    enabled: bool
    program: str


def ps_quote(s: str) -> str:
    """A PowerShell single-quoted string literal: every quote character PowerShell accepts is doubled."""
    out = "".join(c + c if c in _QUOTES else c for c in str(s))
    if any(ord(c) < 32 for c in out):
        fail("The path contains control characters.")
    return "'" + out + "'"


def check_program(value, exists) -> str:
    p = str(value or "").strip().strip('"').strip()
    if not p:
        fail("Choose the program to block (its .exe file), e.g. C:\\Program Files\\App\\app.exe.")
    if len(p) > MAX_PATH:
        fail("That path is too long.")
    if any(c in p for c in "*?<>|"):
        fail("Choose one program file; wildcards are not allowed.")
    if not ntpath.isabs(p) or not re.match(r"^([A-Za-z]:\\|\\\\)", p):
        fail("Choose the program with Browse… so the full path (starting with a drive like C:\\) is used.")
    if not p.lower().endswith(".exe"):
        fail(f"{ntpath.basename(p)} is not a program (.exe). Pick the app's .exe file, not a shortcut.")
    if ntpath.basename(p).lower() in REFUSE:
        fail(f"{ntpath.basename(p)} is part of Windows; blocking it would cut off Windows' own networking.")
    if "\\windowsapps\\" in p.lower():
        fail("This is a Microsoft Store app. Windows filters Store apps by their package, not their .exe file, so "
             "a rule for this file would not block it. Use Windows Security, Firewall, 'Allow an app' instead.")
    if not exists(p):
        fail(f"Program not found: {p}")
    return ntpath.normpath(p)


def is_windows_program(path: str) -> bool:
    return bool(re.match(r"^[A-Za-z]:\\Windows\\", path, re.I))


def unwrap(x):
    """Windows PowerShell 5.1 sometimes writes an array as {"value": [...], "Count": n}; take the list out."""
    return x["value"] if isinstance(x, dict) and "value" in x and "Count" in x else x


def parse_state(text: str) -> tuple[list[Rule], dict[str, bool]]:
    """(rules made by this app, {profile: firewall on}) from the PowerShell JSON."""
    t = str(text or "").strip().lstrip("\ufeff")
    if not t:
        return [], {}
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave an unreadable list of firewall rules. Try again.")
    if not isinstance(data, dict):
        fail("Windows gave an unreadable list of firewall rules. Try again.")

    def many(x):
        x = unwrap(x)
        return [x] if isinstance(x, dict) else [d for d in x if isinstance(d, dict)] if isinstance(x, list) else []

    rules = [Rule(str(r.get("Name") or ""), str(r.get("DisplayName") or ""), str(r.get("Direction") or ""),
                  str(r.get("Action") or ""), str(r.get("Enabled")).lower() == "true", str(r.get("Program") or ""))
             for r in many(data.get("Rules")) if r.get("Name")]
    profiles = {str(p.get("Profile")): str(p.get("Enabled")).lower() == "true" for p in many(data.get("Profiles"))
                if p.get("Profile")}
    return rules, profiles


def same_program(a: str, b: str) -> bool:
    return ntpath.normcase(ntpath.normpath(a or "")) == ntpath.normcase(ntpath.normpath(b or ""))


def block_script(path: str, directions: list[str], today: str) -> str:
    name = ntpath.basename(path)
    lines = ["$ErrorActionPreference = 'Stop'"]
    for d in directions:
        if d not in ("Outbound", "Inbound"):
            fail("Choose which way to block.")
        label = f"Block {name} ({'outgoing' if d == 'Outbound' else 'incoming'}) - smallApps"
        lines.append(f"New-NetFirewallRule -DisplayName {ps_quote(label)} -Group {ps_quote(GROUP)} -Direction {d} "
                     f"-Program {ps_quote(path)} -Action Block -Profile Any -Enabled True "
                     f"-Description {ps_quote('Made by smallApps Firewall Rule Helper on ' + today)} | Out-Null")
    return "; ".join(lines)


def remove_script(rules: list[Rule]) -> str:
    names = [r.name for r in rules]
    for n in names:
        if not re.fullmatch(r"[\w{}\-.]+", n):
            fail("A firewall rule has an unexpected name; remove it in Windows Defender Firewall instead.")
    return "$ErrorActionPreference = 'Stop'; Remove-NetFirewallRule -Name " + ",".join(ps_quote(n) for n in names)


def friendly_error(text: str) -> str:
    low = str(text or "").lower()
    if "permissiondenied" in low or "access is denied" in low or "access denied" in low:
        return ("Windows refused: firewall rules need administrator rights. Close the app, right-click it, choose "
                "'Run as administrator' and try again.")
    msg = " ".join(str(text or "").split())[:200]
    return f"Windows could not change the firewall. {msg}".strip()


def profile_note(profiles: dict[str, bool]) -> str:
    off = [p for p, on in profiles.items() if not on]
    if not off:
        return ""
    return (f"The firewall is OFF for the {', '.join(off)} network profile{'s' if len(off) > 1 else ''}: rules do "
            "nothing there. Turn it on in Windows Security, Firewall and network protection.")


def table(rules: list[Rule]) -> list[list]:
    return [[r.program, r.direction, r.action, "yes" if r.enabled else "no", r.display] for r in
            sorted(rules, key=lambda r: (r.program.lower(), r.direction))]


COLUMNS = ["Program", "Direction", "Action", "On", "Rule name"]


def describe(v: dict, rules: list[Rule], exists) -> str:
    action = v.get("action")
    if action == BLOCK:
        path = check_program(v.get("program"), exists)
        dirs = DIRECTIONS.get(v.get("direction"))
        if not dirs:
            fail("Choose which way to block.")
        warn = ("\n\nThis program is part of Windows; blocking it may stop Windows features from working."
                if is_windows_program(path) else "")
        ways = " and ".join("outgoing" if d == "Outbound" else "incoming" for d in dirs)
        return (f"Block {ntpath.basename(path)} ({ways} connections) on every network?\n\n{path}{warn}\n\n"
                "This needs administrator rights. Undo it with 'Unblock an app'.")
    if action == UNBLOCK:
        path = check_program(v.get("program"), exists)
        mine = [r for r in rules if same_program(r.program, path)]
        if not mine:
            return ""
        return (f"Remove {len(mine)} block rule{'s' if len(mine) > 1 else ''} for {ntpath.basename(path)}?\n\n"
                + "\n".join(r.display for r in mine) + "\n\nThis needs administrator rights.")
    return ""


def run(v: dict, tools, today: str) -> Result:
    """tools: state_json() -> text, powershell(script) -> (code, text), exists(path) -> bool."""
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = check_program(v.get("program"), tools.exists) if action != LIST else ""
    dirs = DIRECTIONS.get(v.get("direction")) if action == BLOCK else []
    if action == BLOCK and not dirs:
        fail("Choose which way to block.")
    rules, profiles = parse_state(tools.state_json())
    if action == LIST:
        return Result(items=[("Apps blocked by this app", str(len({r.program.lower() for r in rules}))),
                             ("Rules", str(len(rules))),
                             ("Firewall", "on for all networks" if profiles and all(profiles.values())
                              else "OFF for some networks" if profiles else "unknown")],
                      columns=COLUMNS, rows=table(rules),
                      note=profile_note(profiles) or "Only rules made by this app are listed. Unblock an app to remove them.")
    mine = [r for r in rules if same_program(r.program, path)]
    name = ntpath.basename(path)
    if action == BLOCK:
        have = {r.direction for r in mine if r.action == "Block" and r.enabled}
        todo = [d for d in dirs if d not in have]
        if not todo:
            return Result(items=[("Program", name), ("Blocked", "already, nothing added"), ("Rules", str(len(mine)))],
                          columns=COLUMNS, rows=table(mine), note=profile_note(profiles))
        script = block_script(path, todo, today)
    else:
        if not mine:
            return Result(items=[("Program", name), ("Removed", "nothing: this app made no rules for it"),
                                 ("Rules", "0")],
                          note="Rules made in other ways are managed in Windows Defender Firewall (wf.msc).")
        script = remove_script(mine)
    if v.get("dry_run"):
        return Result(items=[("Program", name), ("Changed", "nothing (dry run)"),
                             ("Would", ("add " + ", ".join(todo).lower() + " block rule(s)") if action == BLOCK
                              else f"remove {len(mine)} rule(s)")], text="PowerShell that would run:\n" + script)
    code, out = tools.powershell(script)
    if code != 0:
        fail(friendly_error(out))
    rules, profiles = parse_state(tools.state_json())
    now = [r for r in rules if same_program(r.program, path)]
    if action == BLOCK:
        got = {r.direction for r in now if r.action == "Block" and r.enabled}
        items = [("Program", name), ("Blocked", ", ".join(sorted(got)) or "no rule found after adding"),
                 ("Rules for it", str(len(now)))]
        note = profile_note(profiles) or "Done. Restart the program if it was open; existing connections may stay until then."
    else:
        items = [("Program", name), ("Removed", f"{len(mine) - len(now)} rule(s)"), ("Rules left for it", str(len(now)))]
        note = profile_note(profiles) or "Done: the program can connect again."
    return Result(items=items, columns=COLUMNS, rows=table(now), note=note)
