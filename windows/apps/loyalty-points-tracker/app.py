"""Loyalty Points Tracker — points per customer, earned on purchases and redeemed, in a CSV book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "loyalty-points-tracker",
    "name": "Loyalty Points Tracker",
    "tagline": "Points per customer",
    "button": "Go",
    "inputs": [
        Input("book", "Points book file (.csv)", "file", value=str(Path.home() / "Documents" / "Loyalty points.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Entries are added to the end of this file; old rows are never changed. "
                   "Type a new name to start a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SHOW, options=[core.SHOW, core.BUY, core.USE, core.GIVE]),
        Input("customer", "Customer (name or phone)", help="With Show points: that customer's history. Empty = all"),
        Input("amount", "Purchase amount (Rs)", "number"),
        Input("points", "Points to redeem or give", "number"),
        Input("rate", "Points per Rs 100 spent", "number", value="1",
              help="Your shop's rule (example: 1). Points are rounded down"),
        Input("value", "Value of 1 point (Rs)", "number", value="1",
              help="Discount one point is worth when redeemed (example: Rs 1)"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("note", "Note", help="e.g. bill no., birthday bonus"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
