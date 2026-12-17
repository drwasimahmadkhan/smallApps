"""Gym Member Manager — members, fees and expiry, kept in a CSV fee book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "gym-member-manager",
    "name": "Gym Member Manager",
    "tagline": "Members, fees and expiry",
    "button": "Go",
    "inputs": [
        Input("book", "Members book file (.csv)", "file", value=str(Path.home() / "Documents" / "Gym members.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Each fee paid is added to the end of this file; old rows are never changed. Type a new name to "
                   "start a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("member", "Member", help="Two members with one name: add something, e.g. Ali Raza (Model Town)"),
        Input("phone", "Phone", help="e.g. 0300-1234567. Optional"),
        Input("months", "Months paid for", "number", value="1", help="1 to 36. Paying early adds after the current end"),
        Input("fee", "Fee paid (Rs)", "number", help="e.g. 3000. 0 for a free month"),
        Input("date", "Date paid", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("note", "Note", help="e.g. admission fee included, or paid by EasyPaisa"),
        Input("show", "Show", "select", value=core.ALL, options=core.SHOWS),
        Input("soon_days", "Expiring within (days)", "number", value="7"),
        Input("start", "Fees collected from date", help="Optional, e.g. 01-12-2026"),
        Input("end", "Fees collected to date", help="Optional"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
