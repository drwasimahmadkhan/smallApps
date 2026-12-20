"""Clinic Appointment Book — patient appointments for a small clinic, kept in a CSV book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "clinic-appointment-book",
    "name": "Clinic Appointment Book",
    "tagline": "Patient appointments for a small clinic",
    "button": "Go",
    "inputs": [
        Input("book", "Appointment book file (.csv)", "file",
              value=str(Path.home() / "Documents" / "Clinic appointments.csv"), filetypes=core.CSV_TYPES,
              new_ok=True,
              help="Entries are added to the end of this file; old rows are never changed. Type a new name to start "
                   "a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.DAY, options=core.ACTIONS),
        Input("date", "Date", help="Day first, e.g. 18-12-2026. Empty = today"),
        Input("time", "Time", help="e.g. 6:30 PM or 18:30 (for booking)"),
        Input("patient", "Patient", help="Name. For Patient history: name or phone number"),
        Input("phone", "Phone", help="e.g. 0300-1234567. Optional"),
        Input("note", "Note", help="e.g. follow-up, BP check, fee paid"),
        Input("opens", "Clinic opens", value="5:00 PM"),
        Input("closes", "Clinic closes", value="9:00 PM"),
        Input("slot", "Slot length (minutes)", "number", value="15"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
