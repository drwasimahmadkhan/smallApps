"""Quotation Generator (desktop) — a price quotation worked out line by line and saved as a PDF."""
from datetime import date

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "quotation-generator-desktop",
    "name": "Quotation Generator (desktop)",
    "tagline": "Quotes saved as PDF",
    "button": "Make quotation",
    "inputs": [
        Input("customer", "Customer", help="e.g. Al-Noor Builders, or Mr. Kamran Shah"),
        Input("customer_details", "Customer details", "multiline", help="Optional: address, phone, attention of"),
        Input("subject", "Subject", help="Optional, e.g. Supply of electrical fittings for House 21-B"),
        Input("items", "Items", "multiline",
              help="One per line: Description | Qty | Rate, e.g. Ceiling fan 56 inch | 4 | 8500. "
                   "Rows pasted from Excel (tab between columns) work too"),
        Input("discount", "Discount", help="Optional: 5% of the subtotal, or rupees, e.g. 1500"),
        Input("tax", "Sales tax (%)", "number", value="0",
              help="0 = no tax. Type the rate that applies to you, e.g. 18 (an example; rates change)"),
        Input("valid_days", "Valid for (days)", "number", value="15"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("quote_no", "Quote number", help="Empty = the next number in the register (Q-1 without one)"),
        Input("business", "Your business name", help="Printed at the top"),
        Input("business_details", "Your details", "multiline", help="Optional: address, phone, email, NTN"),
        Input("terms", "Terms", "multiline", help="Optional, e.g. 50% advance with the order. Delivery in 7 days"),
        Input("register", "Quotes register (.csv)", "file", filetypes=core.CSV_TYPES,
              help="Optional: every quote is listed here (opens in Excel) and numbered in turn"),
        Input("out", "Save PDF as", "savefile", filetypes=core.PDF_TYPES,
              help="Empty = Quotation <no> - <customer>.pdf next to the register, or in Documents. "
                   "An existing file is never overwritten"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
