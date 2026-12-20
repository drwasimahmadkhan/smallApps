"""Invoice Generator (desktop) — a sales invoice worked out line by line and saved as a PDF, offline."""
from datetime import date

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "invoice-generator-desktop",
    "name": "Invoice Generator (desktop)",
    "tagline": "Invoices saved as PDF offline",
    "button": "Make invoice",
    "inputs": [
        Input("customer", "Bill to (customer)", help="e.g. Al-Noor Builders, or Mr. Kamran Shah"),
        Input("customer_details", "Customer details", "multiline", help="Optional: address, phone, NTN"),
        Input("items", "Items", "multiline",
              help="One per line: Description | Qty | Rate, e.g. Ceiling fan 56 inch | 4 | 8500. "
                   "Rows pasted from Excel (tab between columns) work too"),
        Input("discount", "Discount", help="Optional: 5% of the subtotal, or rupees, e.g. 1500"),
        Input("tax", "Sales tax (%)", "number", value="0",
              help="0 = no tax. Type the rate that applies to you, e.g. 18 (an example; rates change)"),
        Input("paid", "Received so far (Rs)", help="Optional advance already paid; the PDF shows the balance due"),
        Input("terms_days", "Payment due in (days)", "number", value="15", help="0 = due on receipt"),
        Input("date", "Invoice date", help="Day first, e.g. 17-12-2026. Empty = today"),
        Input("invoice_no", "Invoice number", help="Empty = the next number in the register (INV-1 without one)"),
        Input("reference", "Reference", help="Optional, e.g. PO 4471 or your quotation number"),
        Input("business", "Your business name", help="Printed at the top"),
        Input("business_details", "Your details", "multiline", help="Optional: address, phone, email, NTN/STRN"),
        Input("payment", "Payment details", "multiline",
              help="Optional: how to pay, e.g. bank name and account title (printed on the invoice)"),
        Input("terms", "Terms", "multiline", help="Optional, e.g. Goods once sold will not be taken back"),
        Input("register", "Invoice register (.csv)", "file", filetypes=core.CSV_TYPES,
              help="Optional: every invoice is listed here (opens in Excel) and numbered in turn"),
        Input("out", "Save PDF as", "savefile", filetypes=core.PDF_TYPES,
              help="Empty = Invoice <no> - <customer>.pdf next to the register, or in Documents. "
                   "An existing file is never overwritten"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
