"""Customer Ledger (Khata) — customer credit and payments book kept in a CSV file."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "customer-ledger-khata",
    "name": "Customer Ledger (Khata)",
    "tagline": "Customer credit and payments book",
    "button": "Go",
    "inputs": [
        Input("book", "Khata book file (.csv)", "file", value=str(Path.home() / "Documents" / "Customer khata.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Entries are added to the end of this file; old rows are never changed. "
                   "Type a new name to start a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SHOW, options=[core.SHOW, core.ADD]),
        Input("customer", "Customer", help="With Show balances: that customer's full statement. Empty = all customers"),
        Input("kind", "Entry", "select", value=core.CREDIT, options=[core.CREDIT, core.PAYMENT]),
        Input("amount", "Amount (Rs)", "number"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("note", "Note", help="e.g. 2 bags of flour, or paid by JazzCash"),
        Input("older_than", "Only dues unpaid for at least (days)", "number",
              help="Optional, for the list of all customers: e.g. 30 to see who to call"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
