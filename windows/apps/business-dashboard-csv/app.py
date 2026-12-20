"""Business Dashboard (CSV) — sales totals by period, item, payment and weekday, with charts in a web page."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "business-dashboard-csv",
    "name": "Business Dashboard (CSV)",
    "tagline": "Charts from sales CSV",
    "button": "Make dashboard",
    "inputs": [
        Input("file", "Sales file (.csv)", "file", filetypes=core.CSV_TYPES,
              help="First row = column names. Needs Date and Amount (or Qty and Rate); Item and Payment are used "
                   "when there. The Sales Register's book works as it is. Negative amounts are returns"),
        Input("period", "Totals by", "select", value=core.PERIODS[0], options=core.PERIODS),
        Input("start", "From date", help="Optional, day first, e.g. 01-07-2026"),
        Input("end", "To date", help="Optional"),
        Input("top", "Top items to chart", "number", value="10"),
        Input("save", "Save the dashboard with charts (web page)", "check", value=True),
        Input("out", "Save dashboard as", "savefile", filetypes=core.HTML_TYPES,
              help="Empty = next to the sales file. An existing file is never replaced"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
