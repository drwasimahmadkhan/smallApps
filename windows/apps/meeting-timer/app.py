"""Meeting Timer — agenda timer for meetings: plan each item's start and end and the meeting's cost, then run it live."""
from datetime import datetime

import core
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    now = datetime.now()
    start = (v.get("start") or "").strip() or f"{now:%H:%M}"
    return core.plan(v.get("agenda", ""), start, v.get("people", ""), v.get("rate", ""),
                     v.get("kind", core.PER_HOUR), now)


SPEC = {
    "slug": "meeting-timer",
    "name": "Meeting Timer",
    "tagline": "Agenda timer for meetings",
    "button": "Plan",
    "inputs": [
        Input("agenda", "Agenda (item | minutes, one per line)", "multiline",
              "Welcome | 5\nLast week's numbers | 10\nNew orders | 15\nQuestions | 10\nNext steps | 5",
              help="Minutes may have halves, e.g. Intro | 2.5"),
        Input("start", "Start time", "text", "", help="e.g. 10:30 or 3:00 pm. Empty = now"),
        Input("people", "People attending", "number", "6"),
        Input("rate", "Average pay per person (Rs)", "number", "150,000"),
        Input("kind", "Pay is", "select", core.PER_MONTH, core.RATE_KINDS,
              help="A monthly salary is spread over 22 working days of 8 hours"),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Run meeting timer",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
