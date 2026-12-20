"""Point of Sale (POS) Lite — a billing counter for small shops, with a price list and a sales book in CSV."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, datetime.now())


def confirm(v: dict):
    if v.get("action") == core.CANCEL:
        return (f"Cancel bill {(v.get('bill_no') or '').strip()}? Reversing lines are added to the sales book "
                "and the money is shown as given back.")
    return None


SPEC = {
    "slug": "point-of-sale-pos-lite",
    "name": "Point of Sale (POS) Lite",
    "tagline": "Billing counter for small shops",
    "button": "Go",
    "inputs": [
        Input("products", "Price list (Excel .xlsx or CSV)", "file", filetypes=core.TABLE_TYPES,
              value=str(Path.home() / "Documents" / "Price list.csv"),
              help="Columns Code, Name, Price - keep it up to date in Excel"),
        Input("book", "Sales book (.csv)", "file", filetypes=core.BOOK_TYPES, new_ok=True,
              value=str(Path.home() / "Documents" / "Sales book.csv"),
              help="Every saved bill is added here; old rows are never changed. Type a new name to start a new book"),
        Input("action", "What to do", "select", value=core.PREVIEW, options=core.ACTIONS),
        Input("cart", "Items on the bill: code and quantity, one per line", "multiline", value="",
              help="e.g. M01 2, or M01 x 1.5 for 1.5 kg. A product name works too"),
        Input("discount", "Discount (e.g. 5% or 50)"),
        Input("cash", "Cash received (for change)"),
        Input("round", "Round the total to the nearest rupee", "check", value=True),
        Input("period", "Summary for date or range (empty = today)", help="17-12-2026, or 01-12-2026 to 17-12-2026"),
        Input("bill_no", "Bill number to cancel"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
