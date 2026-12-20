"""Rent Collection Manager — tenants, rent due month by month and receipts, kept in a CSV book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "rent-collection-manager",
    "name": "Rent Collection Manager",
    "tagline": "Tenants, rent and receipts",
    "button": "Go",
    "inputs": [
        Input("book", "Rent book file (.csv)", "file", value=str(Path.home() / "Documents" / "Rent book.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Entries are added to the end of this file; old rows are never changed. Type a new name to start "
                   "a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.DUE, options=core.ACTIONS),
        Input("tenant", "Tenant", help="e.g. Imran Ali. A new tenancy of a returning tenant needs its own name"),
        Input("place", "Property", help="For a new tenant, e.g. Flat B-2 or Shop 3"),
        Input("amount", "Amount (Rs)", "number",
              help="Monthly rent (new tenant or rent change), or the payment, charge or deposit"),
        Input("receipt", "Receipt number", help="Empty = the next number (1, 2, 3...)"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today. A new tenant's rent falls due "
                                   "on this day of every month"),
        Input("note", "Note", help="e.g. electricity bill share, or paid by bank transfer"),
        Input("landlord", "Landlord name (on receipts)", help="Optional, printed at the top of the receipt"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
