"""GST/Sales Tax Report — output tax, further tax and net tax payable from a sales CSV file."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "gst-sales-tax-report",
    "name": "GST/Sales Tax Report",
    "tagline": "Tax summary from sales",
    "button": "Make report",
    "inputs": [
        Input("file", "Sales file (.csv)", "file", filetypes=core.CSV_TYPES,
              help="First row = column names. Needs Date and Amount; may also have Tax rate, Sales tax, "
                   "Buyer NTN (or Registered yes/no). Negative amounts are returns"),
        Input("mode", "The amounts", "select", value=core.INCLUSIVE, options=core.MODES),
        Input("rate", "Sales tax rate (%)", "number", value="18",
              help="Example default: check the current rate. Used for rows without their own rate"),
        Input("further", "Further tax on unregistered buyers (%)", "number", value="0",
              help="Optional, e.g. 4 (check the current rate). Needs a Buyer NTN or Registered column"),
        Input("input_tax", "Input tax paid on purchases (Rs)", "number", value="0",
              help="Optional: tax on your purchase invoices for the same period, to get the net payable"),
        Input("start", "From date", help="Optional, day first, e.g. 01-12-2026"),
        Input("end", "To date", help="Optional, e.g. 31-12-2026"),
        Input("group", "Totals by", "select", value=core.GROUPS[0], options=core.GROUPS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
