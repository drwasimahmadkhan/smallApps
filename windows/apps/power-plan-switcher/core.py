"""Power Plan Switcher core: read Windows power plans, switch between them, set screen-off and sleep times,
and bring back the standard plans that laptops often hide.

Everything goes through Windows' own powercfg tool:
  powercfg /list                      the plans; the active one is marked with *
  powercfg /setactive GUID            switch plan
  powercfg /change monitor-timeout-ac MINUTES   (and -dc for battery, standby-timeout-ac/-dc for sleep)
  powercfg -duplicatescheme GUID      add a copy of a standard plan (High performance, Ultimate Performance...)
The list is read by its GUIDs and brackets, not by its words, so it works in any Windows language.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from smallapps_win.spec import Result, fail, number

SHOW, SWITCH, TIMES, ADD = "Show power plans", "Switch to a plan", "Set screen and sleep times", "Add a standard plan"
ACTIONS = [SHOW, SWITCH, TIMES, ADD]
STANDARD = {
    "Balanced": "381b4222-f694-41f0-9685-ff5bb260df2e",
    "High performance": "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c",
    "Power saver": "a1841308-3541-4fab-bc81-f71556f20b4a",
    "Ultimate Performance": "e9a42b02-d5df-448d-aa00-03f14749eb61",
}
TIMEOUTS = [("screen_ac", "monitor-timeout-ac", "Screen off when plugged in"),
            ("screen_dc", "monitor-timeout-dc", "Screen off on battery"),
            ("sleep_ac", "standby-timeout-ac", "Sleep when plugged in"),
            ("sleep_dc", "standby-timeout-dc", "Sleep on battery")]
MAX_MINUTES = 1440
_GUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
_LINE = re.compile(rf"({_GUID})\s*\((.*)\)\s*(\*)?\s*$")


@dataclass
class Plan:
    guid: str
    name: str
    active: bool


def parse_list(text: str) -> list[Plan]:
    """Plans from 'powercfg /list' output (any language)."""
    plans = []
    for line in str(text or "").splitlines():
        m = _LINE.search(line.strip())
        if m:
            plans.append(Plan(m[1].lower(), m[2].strip(), bool(m[3])))
    return plans


def pick(plans: list[Plan], wanted) -> Plan:
    """A plan by its number in the list (1, 2...), its GUID, its exact name or a unique part of its name."""
    t = " ".join(str(wanted or "").split())
    if not t:
        fail("Type the plan to switch to: its number in the list, or its name (e.g. High performance).")
    if re.fullmatch(r"\d+", t):
        n = int(number(t, "Plan number", integer=True, minimum=1, maximum=max(1, len(plans))))
        return plans[n - 1]
    low = t.lower()
    for p in plans:
        if p.guid == low or p.name.lower() == low:
            return p
    hits = [p for p in plans if low in p.name.lower()]
    if len(hits) == 1:
        return hits[0]
    names = ", ".join(f"{i}. {p.name}" for i, p in enumerate(plans, 1))
    if hits:
        fail(f"\"{t}\" matches more than one plan ({', '.join(p.name for p in hits)}). Type more of the name "
             f"or the number: {names}.")
    fail(f"There is no power plan called \"{t}\". The plans are: {names}.")


def minutes(value, label: str) -> int | None:
    t = str(value or "").strip()
    if not t:
        return None
    if t.lower() in ("never", "off"):
        return 0
    return int(number(t, label, integer=True, minimum=0, maximum=MAX_MINUTES))


def run(v: dict, powercfg) -> Result:
    """powercfg(args) -> (exit code, text output): runs Windows' powercfg (or a stand-in in tests)."""
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    if action == TIMES:   # check the minutes before touching anything
        changes = [(key, label, minutes(v.get(field), label)) for field, key, label in TIMEOUTS]
        changes = [c for c in changes if c[2] is not None]
        if not changes:
            fail("Type at least one time in minutes (0 or 'never' = never).")
    plans = _list(powercfg)
    done: list[list[str]] = []
    if action == SWITCH:
        p = pick(plans, v.get("plan"))
        if p.active:
            done.append([p.name, "is already the active plan"])
        else:
            _call(powercfg, ["/setactive", p.guid], f"switch to {p.name}")
            done.append([p.name, "is now the active plan"])
    elif action == TIMES:
        for key, label, mins in changes:
            _call(powercfg, ["/change", key, str(mins)], label)
            done.append([label, "never" if mins == 0 else f"after {mins} min"])
    elif action == ADD:
        name = v.get("standard")
        if name not in STANDARD:
            fail("Choose which standard plan to add.")
        have = [p for p in plans if p.name.lower() == name.lower() or p.guid == STANDARD[name]]
        if have:
            done.append([name, "is already in the list; nothing added"])
        else:
            code, out = powercfg(["-duplicatescheme", STANDARD[name]])
            if code != 0:
                fail(f"Windows could not add {name} (powercfg code {code}). Some PCs, such as those using Modern "
                     "Standby, allow only the Balanced plan.")
            done.append([name, "added; switch to it with 'Switch to a plan'"])
    if action != SHOW:
        plans = _list(powercfg)    # read back what Windows now says
    active = next((p for p in plans if p.active), None)
    items = [("Active plan", active.name if active else "none marked"), ("Plans", str(len(plans)))]
    rows = [[i, "active" if p.active else "", p.name, p.guid] for i, p in enumerate(plans, 1)]
    if done:
        return Result(items=items, columns=["Setting", "Now"], rows=done,
                      note="Changed with powercfg. " + ("Times apply to the active plan." if action == TIMES else ""))
    return Result(items=items, columns=["No.", "State", "Plan", "GUID"], rows=rows,
                  note="To switch, choose 'Switch to a plan' and type the plan's number or name.")


def _list(powercfg) -> list[Plan]:
    code, out = powercfg(["/list"])
    plans = parse_list(out)
    if code != 0 or not plans:
        fail("Windows did not list any power plans (powercfg /list failed). This app works on Windows only.")
    return plans


def _call(powercfg, args: list[str], what: str) -> None:
    code, out = powercfg(args)
    if code != 0:
        msg = " ".join(str(out or "").split())[:200]
        fail(f"Windows could not {what.lower()} (powercfg code {code}). {msg}".strip())
