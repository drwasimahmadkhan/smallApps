"""Tailor Order Book — customers' measurements, orders and delivery dates, kept in a CSV book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "tailor-order-book",
    "name": "Tailor Order Book",
    "tagline": "Measurements and delivery dates",
    "button": "Go",
    "inputs": [
        Input("book", "Order book file (.csv)", "file", value=str(Path.home() / "Documents" / "Tailor orders.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Orders and updates are added to the end of this file; old rows are never changed. "
                   "Type a new name to start a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SHOW,
              options=[core.SHOW, core.ADD, core.CHANGE, core.FIND]),
        Input("order", "Order no", help="Needed to update an order. Empty for a new order = the next number"),
        Input("customer", "Customer name"),
        Input("phone", "Phone", help="e.g. 0300-1234567; also finds a customer's measurements"),
        Input("garment", "Garment", value="Shalwar kameez", help="e.g. Shalwar kameez, Kurta, Waistcoat, Sherwani"),
        Input("measurements", "Measurements (inches)", "multiline",
              help="e.g. Length 40, Chest 21, Waist 19.5, Shoulder 18 1/2, Sleeve 23, Collar 15½, Shalwar 39, "
                   "Bottom 7. Empty for a returning customer = their last ones for this garment"),
        Input("price", "Price (Rs)", "number", help="For an update: only to change the price"),
        Input("paid", "Advance or payment now (Rs)", "number"),
        Input("due", "Delivery date", help="Day first, e.g. 20-12-2026. For an update: only to move the date"),
        Input("status", "Status", "select", value=core.KEEP, options=core.STATUS_CHOICES,
              help="(no change) keeps the status; a new order starts as Received"),
        Input("date", "Date of this entry", help="Empty = today"),
        Input("note", "Note", help="e.g. design, buttons, extra pocket"),
        Input("view", "Show", "select", value=core.VIEWS[0], options=core.VIEWS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
