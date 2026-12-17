"""Bill Reminder (desktop) — recurring bills (electricity, gas, internet, fees, committee) with due-date alerts."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "bill-reminder-desktop",
    "name": "Bill Reminder (desktop)",
    "tagline": "Recurring bill alerts",
    "button": "Go",
    "inputs": [
        Input("book", "Bill book file (.csv)", "file", value=str(Path.home() / "Documents" / "Bills.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Bills and payments are added to the end of this file. Type a new name to start a new book"),
        Input("action", "What to do", "select", value=core.SHOW, options=core.ACTIONS),
        Input("bill", "Bill", help="e.g. LESCO electricity, SNGPL gas, PTCL internet, school fee, committee"),
        Input("amount", "Amount (Rs)", "number",
              help="Adding: the usual amount. Paying: what you paid (empty = the usual amount)"),
        Input("due", "First due date (new bill)", help="Day first, e.g. 10-01-2027. Later dates follow from it"),
        Input("repeat", "Repeats", "select", value="Monthly", options=list(core.REPEATS)),
        Input("paid_on", "Date paid", help="Empty = today"),
        Input("alert", "Alert me this many days before", "number", value="5", help="0 to 60"),
        Input("note", "Note", help="e.g. reference no. or how you paid"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
