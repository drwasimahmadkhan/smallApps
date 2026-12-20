"""Barcode Scanner Billing — scan items (a USB scanner types the code and Enter) into a bill with a receipt."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, datetime.now())


SPEC = {
    "slug": "barcode-scanner-billing",
    "name": "Barcode Scanner Billing",
    "tagline": "Scan barcodes into a bill",
    "button": "Make bill",
    "inputs": [
        Input("products", "Product file (.csv)", "file", value=str(Path.home() / "Documents" / "Products.csv"),
              filetypes=core.CSV_TYPES,
              help="Columns Barcode, Name, Price. In Excel, format the Barcode column as Text before typing codes"),
        Input("scans", "Scanned barcodes (one per line)", "multiline", value="",
              help="Click here and scan: each scan types a code and a new line. 3*CODE = three of it, "
                   "-CODE = take one off"),
        Input("discount", "Discount", help="e.g. 5% or 100 (rupees). Empty = none"),
        Input("tax", "Sales tax (%)", "number", value=0,
              help="Example default 0. Type the rate that applies to your shop, e.g. 18"),
        Input("round", "Round the total to the nearest rupee", "check", value=True),
        Input("cash", "Cash received (Rs)", "number", help="To work out the change"),
        Input("shop", "Shop name (top of the receipt)"),
        Input("sales", "Sales book (.csv, optional)", "file", value=str(Path.home() / "Documents" / "Sales book.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Each saved bill is added as one row; old rows are never changed. Type a new name to start a new book"),
        Input("save", "Save this bill in the sales book", "check", value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
