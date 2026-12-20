"""Power Plan Switcher — see Windows power plans, switch quickly, set screen-off and sleep times."""
import os
import subprocess

import core
from smallapps_win.spec import Input, fail


def powercfg(args):
    if os.name != "nt":
        fail("Power plans are a Windows feature; this app works on Windows only.")
    try:
        done = subprocess.run(["powercfg", *args], capture_output=True, timeout=30,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        fail(f"powercfg could not run ({e}).")
    raw = done.stdout or b""
    try:
        text = raw.decode("oem")          # the console code page, so plan names keep their letters
    except (LookupError, UnicodeDecodeError):
        text = raw.decode("cp437", errors="replace")
    return done.returncode, text


def confirm(v: dict):
    if v.get("action") == core.SWITCH:
        return f"Switch the power plan to \"{v.get('plan', '').strip()}\"?"
    if v.get("action") == core.TIMES:
        return "Change the screen-off and sleep times of the active power plan?"
    if v.get("action") == core.ADD:
        return f"Add the standard \"{v.get('standard')}\" plan to this computer's power plans?"
    return None


def compute(v: dict):
    return core.run(v, powercfg)


SPEC = {
    "slug": "power-plan-switcher",
    "name": "Power Plan Switcher",
    "tagline": "Change power plans quickly",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.SHOW, options=core.ACTIONS),
        Input("plan", "Plan to switch to", value="High performance",
              help="Its number in the list, its name, or part of it (e.g. saver)"),
        Input("screen_ac", "Screen off when plugged in (minutes)", "number", help="0 = never. Empty = leave as it is"),
        Input("screen_dc", "Screen off on battery (minutes)", "number"),
        Input("sleep_ac", "Sleep when plugged in (minutes)", "number"),
        Input("sleep_dc", "Sleep on battery (minutes)", "number"),
        Input("standard", "Standard plan to add", "select", value="High performance", options=list(core.STANDARD),
              help="Laptops often hide High performance; Ultimate Performance is for desktops"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
