"""Pharmacy Stock Expiry Tracker — medicines by batch and expiry, with what has expired or will soon."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "pharmacy-stock-expiry-tracker",
    "name": "Pharmacy Stock Expiry Tracker",
    "tagline": "Medicines nearing expiry",
    "button": "Go",
    "inputs": [
        Input("book", "Stock book file (.csv)", "file", value=str(Path.home() / "Documents" / "Pharmacy stock.csv"),
              filetypes=core.CSV_TYPES,
              help="Entries are added to the end of this file; old rows are never changed. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.REPORT, options=core.ACTIONS),
        Input("days", "Expiring within (days)", "number", value="90", help="e.g. 90 to see three months ahead"),
        Input("show", "Show", "select", value=core.SHOWS[0], options=core.SHOWS),
        Input("find", "Search", help="Optional: part of a medicine, batch or supplier name"),
        Input("medicine", "Medicine", help="Put the pack in the name, e.g. Panadol 500mg (strip)"),
        Input("batch", "Batch no", help="As on the pack. Sold / removed without a batch: earliest expiry first"),
        Input("expiry", "Expiry", help="As on the pack, e.g. 03/2027 (= end of March 2027) or 15-03-2027"),
        Input("qty", "Qty", "number", help="Whole units: strips, bottles, boxes. Count: the number on the shelf"),
        Input("cost", "Cost (Rs per unit)", "number", help="Stock in: purchase price of one unit"),
        Input("supplier", "Supplier", help="Stock in: e.g. the distributor, for returns"),
        Input("date", "Date of this entry", help="Day first. Empty = today"),
        Input("note", "Note", help="e.g. invoice no, or returned to distributor"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
