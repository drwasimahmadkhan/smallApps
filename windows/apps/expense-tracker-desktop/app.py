"""Expense Tracker (desktop) — personal expenses with month and year reports, kept in a CSV book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "expense-tracker-desktop",
    "name": "Expense Tracker (desktop)",
    "tagline": "Personal expenses with reports",
    "button": "Go",
    "inputs": [
        Input("book", "Expense book file (.csv)", "file", value=str(Path.home() / "Documents" / "My expenses.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Expenses are added to the end of this file; old rows are never changed. Type a new name to start "
                   "a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.MONTH, options=core.ACTIONS),
        Input("category", "Category", help="e.g. Groceries, Petrol, Bills, School fees, Eating out, Medicine"),
        Input("amount", "Amount (Rs)", "number"),
        Input("paid_by", "Paid by", "select", value="Cash", options=core.PAID_BY),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("note", "Note", help="e.g. K-Electric bill, or Imtiaz weekly shopping"),
        Input("month", "Month", help="For reports, e.g. Dec-2026. Empty = this month (Year by month: this year)"),
        Input("budget", "Monthly budget", "multiline",
              help="Optional, one per line: Total = 80000, then any categories, e.g. Groceries = 25000"),
        Input("find", "Find", help="For Find expenses: a word from the category or note, e.g. petrol"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
