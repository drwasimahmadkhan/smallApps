"""Delivery Challan Maker — a delivery note listing the goods sent, saved as a PDF to print and sign."""
from datetime import date

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "delivery-challan-maker",
    "name": "Delivery Challan Maker",
    "tagline": "Delivery notes to print",
    "button": "Make challan PDF",
    "inputs": [
        Input("customer", "Deliver to (customer)", help="e.g. Al-Noor Builders"),
        Input("customer_details", "Delivery address", "multiline", help="Optional: site address, phone, contact person"),
        Input("items", "Goods", "multiline",
              value="Cement bag OPC 50 kg | 120 | bags\nSteel bar 12 mm | 2.5 | tons | Grade 60\nSand | 2 | trucks",
              help="One per line: Description | Qty | Unit | Remarks (unit and remarks optional). "
                   "Rows pasted from Excel work too"),
        Input("challan_no", "Challan number", help="Empty = the next number in the register (DC-1 without one)"),
        Input("date", "Date", help="Day first, e.g. 17-12-2026. Empty = today"),
        Input("reference", "Ref / PO / invoice no", help="Optional: the customer's order or your bill number"),
        Input("vehicle", "Vehicle no", help="Optional, e.g. LES-1234"),
        Input("driver", "Driver / transporter", help="Optional: name and phone"),
        Input("copies", "Copies in the PDF", "select", value=core.COPIES[1], options=core.COPIES),
        Input("business", "Your business name", help="Printed at the top"),
        Input("business_details", "Your details", "multiline", help="Optional: address, phone, NTN"),
        Input("note", "Note", "multiline", help="Optional, e.g. Unload at gate 2. Report shortage within 24 hours"),
        Input("register", "Challan register (.csv)", "file", filetypes=core.CSV_TYPES,
              help="Optional: every challan is listed here and the next number comes from it"),
        Input("out", "Save PDF as", "savefile", filetypes=core.PDF_TYPES,
              help="Empty = Documents (or the register's folder). An existing file is never replaced"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
