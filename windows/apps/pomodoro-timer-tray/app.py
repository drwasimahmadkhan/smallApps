"""Pomodoro Timer (tray) — focus timer in a small always-on-top window (the framework has no tray icon), with a
session plan and an optional CSV log of finished pomodoros."""
from datetime import datetime

import core
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    return core.run(v, datetime.now())


SPEC = {
    "slug": "pomodoro-timer-tray",
    "name": "Pomodoro Timer (tray)",
    "tagline": "Focus timer in the system tray",
    "button": "Show",
    "inputs": [
        Input("focus", "Focus minutes", "number", "25"),
        Input("short", "Short break (minutes)", "number", "5"),
        Input("long", "Long break (minutes)", "number", "15"),
        Input("every", "Long break after how many focus blocks", "number", "4", help="0 = no long breaks"),
        Input("task", "What you are working on (optional)", "text", "", help="Written in the log with each pomodoro"),
        Input("auto_breaks", "Start breaks by themselves", "check", True),
        Input("auto_focus", "Start the next focus by itself after a break", "check", False),
        Input("log", "Pomodoro log (optional .csv)", "file", "", filetypes=[("CSV log", "*.csv")], new_ok=True,
              help="Each finished pomodoro is added as a row; type a new name to start a new log. Empty = no log"),
        Input("show", "Show", "select", core.SHOW[0], core.SHOW),
        Input("start", "Session plan: start time", "text", "", help="e.g. 09:00 or 2:30 pm. Empty = now"),
        Input("count", "Session plan: pomodoros", "number", "4"),
        Input("from", "Log summary: from date", "text", "", help="e.g. 2026-12-01. Empty = from the start"),
        Input("to", "Log summary: to date", "text", "", help="Empty = to the end"),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Open timer window",
    "form_button": "Settings / plan / log…",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
