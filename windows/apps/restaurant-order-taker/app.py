"""Restaurant Order Taker — table orders, kitchen slips (KOT) and bills, kept in a CSV orders book."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, datetime.now())


def confirm(v: dict):
    if v.get("action") == core.CLOSE:
        return (f"Close table {(v.get('table') or '').strip()} as paid by {v.get('payment') or 'Cash'}? "
                "The bill is added to the orders book and the table is freed.")
    return None


SPEC = {
    "slug": "restaurant-order-taker",
    "name": "Restaurant Order Taker",
    "tagline": "Table orders and kitchen slips",
    "button": "Go",
    "inputs": [
        Input("menu", "Menu (Excel .xlsx or CSV)", "file", filetypes=core.TABLE_TYPES,
              value=str(Path.home() / "Documents" / "Menu.csv"),
              help="Columns Code, Item, Price, and Station if you have more than one kitchen (Tandoor, Drinks...)"),
        Input("book", "Orders book (.csv)", "file", filetypes=core.BOOK_TYPES, new_ok=True,
              value=str(Path.home() / "Documents" / "Orders book.csv"),
              help="Every order is added here; old rows are never changed. Type a new name to start a new book"),
        Input("action", "What to do", "select", value=core.SEND, options=core.ACTIONS),
        Input("table", "Table", value="", help="e.g. 5, Family 2 or Takeaway 3"),
        Input("items", "Items to send: code and quantity, one per line", "multiline", value="",
              help="e.g. K01 2, T01 1 (no onion), or T02 -1 to take one back. A dish name works too"),
        Input("discount", "Discount on the food (e.g. 10% or 500)"),
        Input("service", "Service charge %", value="0", help="0 if you do not charge one"),
        Input("tax", "Sales tax %", value="16",
              help="Example only: check the rate your province's revenue authority sets (it can differ for card "
                   "and cash payments)"),
        Input("payment", "Paid by", "select", value=core.PAYMENTS[0], options=core.PAYMENTS),
        Input("cash", "Cash received (for change)"),
        Input("round", "Round the bill to the nearest rupee", "check", value=True),
        Input("day", "Day for the summary (empty = today)", help="e.g. 17-12-2026"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
