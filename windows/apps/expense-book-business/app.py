"""Expense Book (business) — business expenses by category, kept in a CSV book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "expense-book-business",
    "name": "Expense Book (business)",
    "tagline": "Business expenses by category",
    "button": "Go",
    "inputs": [
        Input("book", "Expense book file (.csv)", "file", value=str(Path.home() / "Documents" / "Business expenses.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Expenses are added to the end of this file; old rows are never changed. "
                   "Type a new name to start a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SHOW, options=[core.SHOW, core.ADD]),
        Input("category", "Category", help="e.g. Rent, Salaries, Electricity, Transport, Repairs, Packing"),
        Input("amount", "Amount (Rs)", "number"),
        Input("paid", "Paid from", "select", value="Cash", options=core.PAID_FROM),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("note", "Note", help="e.g. bill no., who was paid"),
        Input("start", "Report from date", help="Empty = from the first expense"),
        Input("end", "Report to date", help="Empty = up to the last expense"),
        Input("group", "Totals by", "select", value=core.GROUPS[0], options=core.GROUPS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
