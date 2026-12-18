"""Reminder Popup — timed reminders with messages: list when each reminder pops up, and pop them up in a live
window that comes to the front."""
from datetime import datetime

import core
from smallapps_win.live import parse_date_time
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    start = (v.get("from") or "").strip()
    now = parse_date_time(start, "List from") if start else datetime.now().replace(second=0, microsecond=0)
    return core.schedule(v.get("reminders", ""), now, v.get("hours", "24"), v.get("snooze", "5"))


SPEC = {
    "slug": "reminder-popup",
    "name": "Reminder Popup",
    "tagline": "Timed reminders with messages",
    "button": "List coming reminders",
    "inputs": [
        Input("reminders", "Reminders (when, then the message; one per line)", "multiline",
              "in 20 min Take the roti off the tawa\nat 2:30 pm Call the bank about the card\n"
              "every 2 h from 09:00 to 17:00 Stand up and drink water\ndaily 21:00 Plan tomorrow",
              help="When: in 20 min / in 1h30m, at 14:30, a date and time like 20-12-2026 10:00, "
                   "every 45 min, every 2 h from 09:00 to 17:00, daily 21:00. Lines starting with # are ignored"),
        Input("snooze", "Snooze (minutes)", "number", "5"),
        Input("hours", "Hours to look ahead", "number", "24"),
        Input("from", "List from", "text", "", help="Empty = now. Or a date and time, e.g. 2026-12-21 08:00"),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Use these reminders in the pop-up window",
    "form_button": "Plan / list reminders…",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
