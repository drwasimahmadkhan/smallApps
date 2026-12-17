"""Countdown Widget — countdown to an event: time and working days left, milestones, and a small live window."""
from datetime import datetime

import core
from smallapps_win.live import parse_date_time
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    start = (v.get("from") or "").strip()
    now = parse_date_time(start, "Count from", need_time=False) if start else datetime.now().replace(microsecond=0)
    return core.plan(v.get("name", ""), v.get("when", ""), now, v.get("weekend", core.WEEKEND_NAMES[0]))


def live(v: dict):
    return core.make_view(v)


SPEC = {
    "slug": "countdown-widget",
    "name": "Countdown Widget",
    "tagline": "Countdown to an event on the desktop",
    "button": "Work out",
    "inputs": [
        Input("name", "Event", "text", "", help="e.g. Eid holidays, Board exams, Wedding"),
        Input("when", "Event date and time", "text", "",
              help="e.g. 2027-03-20 or 20-03-2027 9:00 am (a date alone means midnight at its start)"),
        Input("weekend", "Weekend days (not counted as working days)", "select", core.WEEKEND_NAMES[0],
              core.WEEKEND_NAMES),
        Input("from", "Count from", "text", "", help="Empty = now. Or a date, e.g. 01-03-2027"),
    ],
    "compute": compute,
    "live": live,
    "live_button": "Start countdown window",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
