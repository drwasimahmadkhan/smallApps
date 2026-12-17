"""Fee Collection Register — school fee charged each month, receipts and dues, kept in a CSV register."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "fee-collection-register",
    "name": "Fee Collection Register",
    "tagline": "School fee receipts and dues",
    "button": "Go",
    "inputs": [
        Input("book", "Fee register file (.csv)", "file", value=str(Path.home() / "Documents" / "Fee register.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Entries are added to the end of this file; old rows are never changed. Type a new name to start "
                   "a new register. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.DUES, options=core.ACTIONS),
        Input("student", "Student", help="Name, e.g. Ali Raza. Two students with one name: add the father's name. "
                                         "Empty with Charge = the whole class (or school)"),
        Input("cls", "Class", help="e.g. 7-B. With Dues list or Charge: only this class. Empty = all classes"),
        Input("month", "Fee month", help="For Charge, e.g. Dec-2026"),
        Input("amount", "Amount (Rs)", "number",
              help="Payment or concession amount. With Charge: the monthly fee; empty = each student's last fee"),
        Input("receipt", "Receipt number", help="Empty = the next number (1, 2, 3...). Type one to follow a printed receipt book"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("note", "Note", help="e.g. sibling discount, or paid by bank transfer"),
        Input("school", "School name (on receipts)", help="Optional, printed at the top of the receipt"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
