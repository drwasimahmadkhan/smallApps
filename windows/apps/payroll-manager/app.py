"""Payroll Manager — a month's salaries with absents, overtime and deductions, and salary slips as a PDF."""
from datetime import date

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "payroll-manager",
    "name": "Payroll Manager",
    "tagline": "Staff salaries and slips",
    "button": "Work out salaries",
    "inputs": [
        Input("staff", "Staff list (first row = column names)", "multiline",
              value="Name | Designation | Basic | House rent allowance | Absent days | Overtime hours | Advance | Income tax\n"
                    "Ali Raza | Salesman | 40000 | 5000 | 2 | 10 | 3000 | 0\n"
                    "Sana Bibi | Cashier | 31000 | 0 | 0 | 0 | 0 | 500",
              help="Paste from Excel or use | between columns. Name and Basic are needed; add any allowance "
                   "columns, Absent days, Overtime hours, and deduction columns such as Advance, Loan, Income tax"),
        Input("staff_file", "Or read the staff list from (.csv)", "file", filetypes=core.CSV_TYPES,
              help="Optional: a CSV with the same columns; used instead of the box"),
        Input("month", "Month", help="e.g. 12-2026 or Dec 2026. Empty = this month"),
        Input("basis", "Day rate = monthly pay divided by", "select", value=core.BASES[0], options=core.BASES),
        Input("hours", "Hours in a working day", "number", value="8"),
        Input("ot_rate", "Overtime paid at (times the hourly rate)", "number", value="2",
              help="2 = double, as the Factories Act sets for factory workers"),
        Input("eobi", "EOBI employee share (Rs a month, each)", "number", value="0",
              help="Example only: check the current amount. 0 = no EOBI deduction"),
        Input("business", "Business name (on the slips)"),
        Input("out", "Save salary slips (PDF) as", "savefile", filetypes=core.SLIP_TYPES,
              help="Optional: two slips to an A4 page. An existing file is never replaced"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
