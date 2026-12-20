"""Sales Register — daily sales with totals, kept in a CSV book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "sales-register",
    "name": "Sales Register",
    "tagline": "Daily sales with totals",
    "button": "Go",
    "inputs": [
        Input("book", "Sales book file (.csv)", "file", value=str(Path.home() / "Documents" / "Sales register.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Sales are added to the end of this file; old rows are never changed. "
                   "Type a new name to start a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SHOW, options=[core.SHOW, core.ADD]),
        Input("item", "Item sold"),
        Input("qty", "Qty", "number", value="1", help="Up to 3 decimals, e.g. 1.5 kg"),
        Input("rate", "Rate (Rs per unit)", "number"),
        Input("discount", "Discount on this sale (Rs)", "number", value="0"),
        Input("payment", "Paid by", "select", value="Cash", options=core.PAYMENTS),
        Input("date", "Date of sale", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("note", "Note"),
        Input("start", "Report from date", help="Empty = from the first sale"),
        Input("end", "Report to date", help="Empty = up to the last sale"),
        Input("group", "Totals by", "select", value="Day", options=core.GROUPS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
