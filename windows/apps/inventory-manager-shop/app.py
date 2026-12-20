"""Inventory Manager (shop) — stock and sales for a small shop, kept in a CSV stock book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "inventory-manager-shop",
    "name": "Inventory Manager (shop)",
    "tagline": "Stock and sales for a small shop",
    "button": "Go",
    "inputs": [
        Input("book", "Stock book file (.csv)", "file", value=str(Path.home() / "Documents" / "Shop stock.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Entries are added to the end of this file; old rows are never changed. Type a new name to start "
                   "a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("item", "Item", help="Put the unit in the name, e.g. Sugar (kg) or Surf Excel 1 kg (packet)"),
        Input("kind", "Entry", "select", value=core.SALE, options=core.KINDS),
        Input("qty", "Qty", "number",
              help="Up to 3 decimals. For Stock count: the quantity counted. For Reorder level: the level"),
        Input("rate", "Rate (Rs per unit)", "number", help="Stock in: cost per unit. Sale: sale price per unit"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("note", "Note", help="e.g. supplier or bill no."),
        Input("start", "Sales from date", help="Optional: count sales and profit from this date"),
        Input("end", "Up to date", help="Empty = now. Stock is shown as it was on this date"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
