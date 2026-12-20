"""Journal (desktop) — write dated diary entries and search them, offline."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, datetime.now())


SPEC = {
    "slug": "journal-desktop",
    "name": "Journal (desktop)",
    "tagline": "Private diary with search",
    "button": "Go",
    "inputs": [
        Input("book", "Journal file (.csv)", "file", value=str(Path.home() / "Documents" / "Journal.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Kept only on this computer. Entries are added to the end; type a new name to start a journal"),
        Input("action", "What to do", "select", value=core.WRITE, options=core.ACTIONS),
        Input("entry", "Today's entry", "multiline"),
        Input("mood", "Mood", "select", value=core.NO_MOOD, options=core.MOODS,
              help="When searching: only entries with this mood"),
        Input("tags", "Tags", help="e.g. family, travel, eid (one word each)"),
        Input("date", "Date", help="Day first, e.g. 15-12-2026. Empty = today"),
        Input("time", "Time", help="Empty = now (for today's entries)"),
        Input("words", "Search for", help='e.g. rain "long drive" -office #family'),
        Input("from", "From date (search)"),
        Input("to", "To date (search)"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
