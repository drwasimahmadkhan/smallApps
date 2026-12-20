"""Attendance Register — daily attendance for a class or team, kept in a CSV register."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "attendance-register",
    "name": "Attendance Register",
    "tagline": "Daily attendance for a class or team",
    "button": "Go",
    "inputs": [
        Input("book", "Register file (.csv)", "file", value=str(Path.home() / "Documents" / "Attendance register.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Days are added to the end of this file; old rows are never changed. Type a new name to start "
                   "a new register (one file per class or team). It opens in Excel too"),
        Input("action", "What to do", "select", value=core.MARK, options=core.ACTIONS),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("absent", "Absent", "multiline", help="Names, one per line or with commas. Everyone not listed is Present"),
        Input("leave", "On leave", "multiline", help="Names, one per line or with commas"),
        Input("late", "Late", "multiline", help="Names, one per line or with commas (late counts as attended)"),
        Input("add_names", "Add to class", "multiline",
              help="New names, one per line. On the first day, type the whole class here"),
        Input("remove_names", "Remove from class", "multiline", help="People who have left, from this day on"),
        Input("name", "Name", help="For Correct one entry, or for Report: that person's day-by-day record"),
        Input("status", "Correct to", "select", value=core.PRESENT, options=core.STATUSES),
        Input("note", "Note", help="e.g. sports day, or the reason for a correction"),
        Input("start", "Report from date", help="Empty = from the first day marked"),
        Input("end", "Report to date", help="Empty = up to the last day marked"),
        Input("below", "Only people below attendance (%)", "number", help="Optional, e.g. 75 for exam eligibility"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
