"""Stock Valuation — inventory value by moving weighted average cost, from a CSV stock book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "stock-valuation",
    "name": "Stock Valuation",
    "tagline": "Inventory value by average cost",
    "button": "Go",
    "inputs": [
        Input("book", "Stock book file (.csv)", "file", value=str(Path.home() / "Documents" / "Stock book.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Entries are added to the end of this file; old rows are never changed. "
                   "Type a new name to start a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SHOW, options=[core.SHOW, core.ADD]),
        Input("item", "Item", help="e.g. Basmati rice (kg). With Show: that item's movements. Empty = all items"),
        Input("kind", "Entry", "select", value=core.PURCHASE, options=core.KINDS),
        Input("qty", "Qty", "number", help="Up to 3 decimals"),
        Input("rate", "Rate (Rs per unit)", "number",
              help="Cost per unit for a purchase or opening stock; sale price for a sale; empty for stock out"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("note", "Note"),
        Input("start", "Sales from date", help="Optional: count sales and profit from this date"),
        Input("end", "Value stock on date", help="Empty = now (after every entry)"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
