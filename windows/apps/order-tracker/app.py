"""Order Tracker — customer orders, payments, due dates and status, kept in a CSV book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "order-tracker",
    "name": "Order Tracker",
    "tagline": "Customer orders and status",
    "button": "Go",
    "inputs": [
        Input("book", "Order book file (.csv)", "file", value=str(Path.home() / "Documents" / "Orders.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="New orders and updates are added to the end of this file; old rows are never changed. "
                   "Type a new name to start a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SHOW, options=[core.SHOW, core.ADD, core.CHANGE]),
        Input("order", "Order no", help="Needed to update an order. Empty for a new order = the next number"),
        Input("customer", "Customer (new order)"),
        Input("phone", "Phone (new order)", help="e.g. 0300-1234567"),
        Input("details", "What was ordered (new order)"),
        Input("amount", "Price (Rs)", "number", help="Needed for a new order; for an update, only to change the price"),
        Input("paid", "Paid now (Rs)", "number", help="Advance with a new order, or a payment with an update"),
        Input("due", "Due date", help="Day first, e.g. 20-12-2026. For an update: only to move the date"),
        Input("status", "Status", "select", value=core.KEEP, options=core.STATUS_CHOICES,
              help="(no change) keeps the status; a new order starts as New"),
        Input("date", "Date of this entry", help="Empty = today"),
        Input("note", "Note"),
        Input("view", "Show", "select", value=core.VIEWS[0], options=core.VIEWS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
