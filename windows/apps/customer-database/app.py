"""Customer Database — the customer list in a CSV file, with codes, search and export to CSV or vCard."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "customer-database",
    "name": "Customer Database",
    "tagline": "Customers with search and export",
    "button": "Go",
    "inputs": [
        Input("book", "Customer file (.csv)", "file", value=str(Path.home() / "Documents" / "Customers.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Changes are added to the end of this file; old rows are never changed. Type a new name to "
                   "start a new file. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SEARCH, options=core.ACTIONS),
        Input("find", "Search", help="Any words or part of a number, e.g. gulberg wholesale or 4567. Empty = everyone"),
        Input("code", "Customer code", help="For Change or Mark inactive, e.g. C-0007 (Search shows the codes)"),
        Input("name", "Name", help="For Add (needed) or Change (empty = keep), e.g. Al-Noor Builders"),
        Input("phone", "Phone", help="e.g. 0300-1234567. With Change: empty = keep, - = empty it"),
        Input("email", "Email"),
        Input("city", "City", help="Also a filter for Search and Export"),
        Input("address", "Address"),
        Input("type", "Type", "select", value=core.ANY, options=[core.ANY] + core.TYPES,
              help="Also a filter for Search and Export"),
        Input("tax_id", "NTN / CNIC", help="Optional, e.g. 1234567-8 or 35202-1234567-1"),
        Input("limit", "Credit limit (Rs)", "number", help="Optional: how much credit you allow this customer"),
        Input("note", "Note"),
        Input("inactive", "Show inactive customers too", "check", value=False),
        Input("allow_same_name", "Same name is a different customer (Add)", "check", value=False),
        Input("out", "Export to", "savefile", filetypes=core.EXPORT_TYPES,
              help="End the name with .csv (Excel, billing or SMS software) or .vcf (phones). Never replaces a file"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
