"""Rental Equipment Tracker — items rented out, when they are due back, and the rent owed."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "rental-equipment-tracker",
    "name": "Rental Equipment Tracker",
    "tagline": "Items rented and due back",
    "button": "Go",
    "inputs": [
        Input("book", "Rental book file (.csv)", "file", value=str(Path.home() / "Documents" / "Rentals.csv"),
              filetypes=core.CSV_TYPES,
              help="Entries are added to the end of this file; old rows are never changed. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.DUE, options=core.ACTIONS),
        Input("rental", "Rental no", help="e.g. R-12. Empty with Rent out = a new rental with the next number"),
        Input("customer", "Customer (Rent out)", help="e.g. Ali Raza"),
        Input("phone", "Phone (Rent out)", help="Optional, e.g. 0300-1234567"),
        Input("item", "Item", help="e.g. Chairs, Generator 5 kVA, Scaffolding pipe"),
        Input("qty", "Qty", "number", help="Return: empty = all of that item still out"),
        Input("rate", "Rate (Rs per item per day)", "number"),
        Input("due", "Due back", help="Rent out: day first, e.g. 20-12-2026"),
        Input("amount", "Amount (Rs)", "number", help="Rent out: deposit taken. Payment or Extra charge: the amount"),
        Input("date", "Date of this entry", help="Day first. Empty = today"),
        Input("note", "Note", help="e.g. one table broken, or paid by JazzCash"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
