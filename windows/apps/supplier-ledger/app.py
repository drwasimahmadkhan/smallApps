"""Supplier Ledger — purchases and payments to suppliers, kept in a CSV book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "supplier-ledger",
    "name": "Supplier Ledger",
    "tagline": "Purchases and payments to suppliers",
    "button": "Go",
    "inputs": [
        Input("book", "Supplier book file (.csv)", "file", value=str(Path.home() / "Documents" / "Supplier ledger.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Entries are added to the end of this file; old rows are never changed. "
                   "Type a new name to start a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SHOW, options=[core.SHOW, core.ADD]),
        Input("supplier", "Supplier", help="With Show balances: that supplier's full statement. Empty = all suppliers"),
        Input("kind", "Entry", "select", value=core.CREDIT, options=core.KINDS,
              help="Cash purchase counts as a purchase and its payment together"),
        Input("amount", "Amount (Rs)", "number"),
        Input("bill", "Bill no", help="Optional: the supplier's bill or invoice number"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("note", "Note", help="e.g. 20 cartons, cheque no. 123456"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
