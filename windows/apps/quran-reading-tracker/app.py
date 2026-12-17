"""Quran Reading Tracker — a daily recitation log in a CSV file, with khatm, juz and streak progress."""
from datetime import date

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "quran-reading-tracker",
    "name": "Quran Reading Tracker",
    "tagline": "Track daily recitation progress",
    "button": "Save / show",
    "inputs": [
        Input("log", "Reading log (.csv)", "file", filetypes=core.CSV_TYPES, new_ok=True,
              help="Your log file. Type a new name to start one; it opens in Excel"),
        Input("action", "What to do", "select", value=core.ACTIONS[0], options=core.ACTIONS),
        Input("from", "From", help="e.g. 2:142, Baqarah 142, Surah 36 (whole surah) or Juz 3 / Para 3"),
        Input("to", "To", help="e.g. 2:252. Empty = to the end of what From names (a whole surah or juz)"),
        Input("date", "Date read", help="Day first, e.g. 17-12-2026. Empty = today"),
        Input("note", "Note", help="Optional, e.g. after Fajr"),
        Input("target", "Finish this khatm by", help="Optional date; shows how many ayahs a day that needs"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
