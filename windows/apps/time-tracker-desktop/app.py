"""Time Tracker (desktop) — start and stop timers per project and see hours (and amounts) per project."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, datetime.now())


SPEC = {
    "slug": "time-tracker-desktop",
    "name": "Time Tracker (desktop)",
    "tagline": "Track time per project",
    "button": "Go",
    "inputs": [
        Input("book", "Time log file (.csv)", "file", value=str(Path.home() / "Documents" / "Time log.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Each start, stop and entry is added to the end of this file. Type a new name to start a new log"),
        Input("action", "What to do", "select", value=core.SHOW, options=core.ACTIONS),
        Input("project", "Project", help="e.g. Client website. To stop, it can be left empty"),
        Input("hours", "Time spent (by hand)", help="e.g. 1:30, 1.5 or 1h 30m"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("time", "At time", help="Start or stop at this time, e.g. 9:15 or 5:40 pm. Empty = now. "
                                      "Use it to fix a timer you forgot to stop"),
        Input("note", "Note"),
        Input("period", "Report period", "select", value=core.PERIODS[1], options=core.PERIODS),
        Input("from", "From date"),
        Input("to", "To date"),
        Input("group", "Group by", "select", value=core.GROUPS[0], options=core.GROUPS),
        Input("rate", "Rate (Rs per hour, optional)", "number", help="To work out what to bill"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
