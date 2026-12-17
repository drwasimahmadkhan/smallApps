"""Library Manager — books issued and returned, kept in a CSV library book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "library-manager",
    "name": "Library Manager",
    "tagline": "Books issued and returned",
    "button": "Go",
    "inputs": [
        Input("book_file", "Library book file (.csv)", "file", value=str(Path.home() / "Documents" / "Library.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Entries are added to the end of this file; old rows are never changed. Type a new name to start "
                   "a new library book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.OUT, options=core.ACTIONS),
        Input("book", "Book (code or title)", help="Give each copy its own code, e.g. URD-5 #2. "
                                                   "With History: a book or a borrower"),
        Input("borrower", "Borrower", help="e.g. Ayesha Khan (Class 7-B). Needed to issue; optional to return"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("loan_days", "Loan days", "number", value="14", help="Due date = date + loan days"),
        Input("fine", "Fine per day late (Rs)", "number", value="0", help="Example: 5. 0 = no fines"),
        Input("max_books", "Most books one borrower may have", "number", help="Optional, e.g. 2"),
        Input("note", "Note"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
