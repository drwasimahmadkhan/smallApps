"""Brightness Control core: work out the new brightness, read Windows' answers, describe the change.

Two ways to change brightness, both documented by Microsoft:
  * built-in laptop/tablet screens: WMI class WmiMonitorBrightness (read) and WmiMonitorBrightnessMethods.
    WmiSetBrightness (write), the same switch as the brightness slider in Settings; levels are 0-100 %, and some
    screens only take a few steps (their supported levels are listed in WmiMonitorBrightness.Level);
  * external monitors: DDC/CI through dxva2.dll (GetMonitorBrightness / SetMonitorBrightness). The monitor
    reports its own minimum and maximum, so the percentage is scaled to that range. DDC/CI must be switched on
    in the monitor's own menu; some monitors and most TVs do not support it.
No administrator rights are needed. Nothing else on the PC is changed.
"""
from __future__ import annotations

import json

from smallapps_win.spec import Result, fail, number

SHOW, SET, UP, DOWN = "Show brightness", "Set to a level", "Brighter by a step", "Dimmer by a step"
ACTIONS = [SHOW, SET, UP, DOWN]
ALL, BUILT_IN, EXTERNAL = "All screens", "Built-in screen only", "External monitors only"
WHICH = [ALL, BUILT_IN, EXTERNAL]
PRESETS = {"(type a level)": None, "Night 20%": 20, "Indoors 50%": 50, "Bright room 80%": 80, "Full 100%": 100}
LOW = 10        # below this a screen can look switched off; always asked first
FLOOR = 5       # "Dimmer" steps stop here; going lower takes "Set to a level" (which asks first)

READ_SCRIPT = ("[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
               "$m = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness -ErrorAction SilentlyContinue; "
               "ConvertTo-Json -Compress -InputObject @($m | ForEach-Object { [pscustomobject]@{ "
               "Name = [string]$_.InstanceName; Current = [int]$_.CurrentBrightness; Active = [bool]$_.Active; "
               "Levels = @($_.Level | ForEach-Object { [int]$_ }) } })")


def set_script(level: int) -> str:
    """PowerShell that sets every built-in screen to `level` %. Only a checked whole number goes in."""
    if not isinstance(level, int) or isinstance(level, bool) or not 0 <= level <= 100:
        raise ValueError("level must be a whole number 0-100")
    return ("$ErrorActionPreference = 'Stop'; "
            "Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | ForEach-Object { "
            f"Invoke-CimMethod -InputObject $_ -MethodName WmiSetBrightness -Arguments @{{Timeout = [uint32]1; "
            f"Brightness = [byte]{level}}} | Out-Null }}")


def level(value) -> int:
    return int(number(value, "Brightness level (%)", integer=True, minimum=0, maximum=100))


def step(value) -> int:
    return int(number(value, "Step (%)", integer=True, minimum=1, maximum=100))


def wanted(v: dict) -> tuple[str, int]:
    """(action, level or step) from the inputs, checked."""
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    if v.get("which", ALL) not in WHICH:
        fail("Choose which screens to change.")
    if action == SET:
        preset = v.get("preset") or next(iter(PRESETS))
        if preset not in PRESETS:
            fail("Choose a preset or type a level.")
        return action, PRESETS[preset] if PRESETS[preset] is not None else level(v.get("level"))
    if action in (UP, DOWN):
        return action, step(v.get("step"))
    return action, 0


def new_level(current: int, action: str, amount: int) -> int:
    if action == SET:
        return amount
    if action == UP:
        return min(100, current + amount)
    if action == DOWN:
        return max(current - amount, min(current, FLOOR))
    return current


def snap(target: int, levels: list[int]) -> int:
    """The supported level nearest to target (screens with only a few steps); target itself if none are listed.
    On a tie the brighter one wins, so a small step down never lands on a dark screen by surprise."""
    good = sorted({int(x) for x in levels if 0 <= int(x) <= 100})
    if not good:
        return target
    return min(good, key=lambda x: (abs(x - target), -x))


def parse_wmi(text: str) -> list[dict]:
    """ConvertTo-Json output of READ_SCRIPT -> [{'name', 'current', 'levels'}] for the active screens.
    Empty output (desktop PCs: the WMI class does not exist) gives []."""
    t = (text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave an answer the app could not read about the built-in screen.")
    if isinstance(data, dict):
        data = [data]
    out = []
    for d in data if isinstance(data, list) else []:
        if not isinstance(d, dict) or d.get("Active") is False:
            continue
        lv = d.get("Levels") or []
        out.append({"name": str(d.get("Name") or "Built-in screen"), "current": int(d.get("Current") or 0),
                    "levels": [int(x) for x in (lv if isinstance(lv, list) else [lv])]})
    return out


def friendly_name(instance: str) -> str:
    r"""'DISPLAY\SDC4161\4&2d7e6c5a&0&UID8388688_0' -> 'Built-in screen (SDC4161)'."""
    parts = str(instance or "").split("\\")
    return f"Built-in screen ({parts[1]})" if len(parts) > 1 and parts[1] else "Built-in screen"


def to_percent(raw: int, lo: int, hi: int) -> int:
    """A DDC/CI value in the monitor's own range -> 0-100 %."""
    if hi <= lo:
        return 100 if raw >= hi else 0
    return max(0, min(100, int((raw - lo) * 100 / (hi - lo) + 0.5)))


def from_percent(pct: int, lo: int, hi: int) -> int:
    if hi <= lo:
        return lo
    return lo + int((hi - lo) * pct / 100 + 0.5)


def describe(action: str, amount: int, which: str) -> str:
    where = {ALL: "all screens", BUILT_IN: "the built-in screen", EXTERNAL: "the external monitors"}[which]
    if action == SET:
        text = f"Set the brightness of {where} to {amount}%?"
        if amount < LOW:
            text += f" Below {LOW}% some screens look switched off; brighten with the keyboard keys or this app."
        return text
    return f"Make {where} {amount}% {'brighter' if action == UP else 'dimmer'}?"


def table(rows: list[dict], action: str) -> Result:
    """rows: {'name', 'kind', 'before', 'after', 'status'} for each screen."""
    if not rows:
        fail("No screen here lets Windows change its brightness: desktop monitors need DDC/CI switched on in the "
             "monitor's own menu (and some do not have it); TVs and many docks do not pass it on.")
    first = rows[0]
    head = ("Brightness" if action == SHOW else "Brightness now", f"{first['after']}%" if first["after"] is not None
            else f"{first['before']}%")
    items = [head, ("Screens found", str(len(rows)))]
    if action != SHOW:
        changed = sum(1 for r in rows if r["status"] == "changed")
        items.append(("Changed", f"{changed} of {len(rows)}"))
    out = [[r["name"], r["kind"], f"{r['before']}%" if r["before"] is not None else "?",
            f"{r['after']}%" if r["after"] is not None else "", r["status"]] for r in rows]
    return Result(items=items, columns=["Screen", "How", "Before", "After", "Result"], rows=out,
                  note="Built-in screens may only take some levels (the nearest one is used). External monitors "
                       "change through DDC/CI, which takes a second or two per monitor.")
