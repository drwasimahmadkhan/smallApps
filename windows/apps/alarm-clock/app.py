"""Alarm Clock — alarms with snooze: list when each alarm rings next, and ring them in a live window."""
from datetime import datetime

import core
from smallapps_win.live import parse_date_time
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    start = (v.get("from") or "").strip()
    now = parse_date_time(start, "List from") if start else datetime.now().replace(second=0, microsecond=0)
    return core.schedule(v.get("alarms", ""), now, v.get("count", "10"), v.get("snooze", "10"))


SPEC = {
    "slug": "alarm-clock",
    "name": "Alarm Clock",
    "tagline": "Alarms with snooze",
    "button": "List next alarms",
    "inputs": [
        Input("alarms", "Alarms (time, repeat, name; one per line)", "multiline",
              "07:00 Weekdays Wake up\n09:00 Sat,Sun Weekend wake up\n13:30 Mon-Fri Lunch break\n"
              "16:45 Once Pick up the children",
              help="Repeat: Daily, Weekdays, Weekends, days like Mon,Wed,Fri or Mon-Thu, a date "
                   "(20-12-2026) or Once. Lines starting with # are ignored"),
        Input("snooze", "Snooze (minutes)", "number", "10"),
        Input("count", "Rings to list", "number", "10"),
        Input("from", "List from", "text", "", help="Empty = now. Or a date and time, e.g. 2026-12-21 06:00"),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Use these alarms in the alarm window",
    "form_button": "Plan / list alarms…",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
