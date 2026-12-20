"""Cash Book — daily cash in and out, kept in a CSV book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "cash-book",
    "name": "Cash Book",
    "tagline": "Daily cash in and out",
    "button": "Go",
    "inputs": [
        Input("book", "Cash book file (.csv)", "file", value=str(Path.home() / "Documents" / "Cash book.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Entries are added to the end of this file; old rows are never changed. Start a new book "
                   "with a Cash in entry for the cash already in hand. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SHOW, options=[core.SHOW, core.ADD]),
        Input("kind", "Entry", "select", value=core.IN, options=[core.IN, core.OUT]),
        Input("amount", "Amount (Rs)", "number"),
        Input("description", "Description", help="e.g. Sales of the day, Electricity bill, Paid to Ali Traders"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("start", "Show from date", help="Empty = from the first entry"),
        Input("end", "Show to date", help="Empty = up to the last entry"),
        Input("view", "Show", "select", value=core.VIEWS[0], options=core.VIEWS),
        Input("counted", "Cash counted in the drawer (Rs)", "number",
              help="Optional: shows whether the cash is short or in excess of the book"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
