"""Break Reminder — remind to stand and stretch: plan the day's work blocks and breaks, then run them live."""
from datetime import datetime

import core
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    return core.day_plan(v.get("start", ""), v.get("end", ""), v.get("work"), v.get("brk"), v.get("every"),
                         v.get("long_brk"), datetime.now())


SPEC = {
    "slug": "break-reminder",
    "name": "Break Reminder",
    "tagline": "Remind to stand and stretch",
    "button": "Plan my day",
    "inputs": [
        Input("work", "Work minutes between breaks", "number", "50"),
        Input("brk", "Short break (minutes)", "number", "5"),
        Input("every", "Long break after how many work blocks", "number", "4", help="0 = no long breaks"),
        Input("long_brk", "Long break (minutes)", "number", "30", help="e.g. for lunch or prayer"),
        Input("start", "Start of the day", "text", "09:00"),
        Input("end", "End of the day", "text", "17:00", help="An end before the start means a night shift"),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Start reminders",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
