"""Habit Tracker (desktop) — mark daily habits done and see current and best streaks."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "habit-tracker-desktop",
    "name": "Habit Tracker (desktop)",
    "tagline": "Daily habits with streaks",
    "button": "Go",
    "inputs": [
        Input("book", "Habit log file (.csv)", "file", value=str(Path.home() / "Documents" / "Habits.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Each mark is added to the end of this file. Type a new name to start a new log"),
        Input("action", "What to do", "select", value=core.MARK, options=core.ACTIONS),
        Input("habit", "Habit", help="e.g. Walk 30 minutes, Read Quran, No sugar"),
        Input("date", "Date", help="Day first, e.g. 15-12-2026, to fill in a day you missed. Empty = today"),
        Input("new", "This is a new habit (its name is close to one I already track)", "check", value=False),
        Input("note", "Note"),
        Input("grid", "Days in the grid", "number", value="7", help=f"1 to {core.MAX_GRID}"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
