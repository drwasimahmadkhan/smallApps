"""Real Estate Listings Manager — properties with their details, price and status, kept in a CSV book."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "real-estate-listings-manager",
    "name": "Real Estate Listings Manager",
    "tagline": "Properties with details and status",
    "button": "Go",
    "inputs": [
        Input("book", "Listings book (.csv)", "file", value=str(Path.home() / "Documents" / "Property listings.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Changes are added as new rows; old rows are never changed. Type a new name to start a new book. "
                   "It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SHOW, options=core.ACTIONS),
        Input("listing", "Listing number (to update or see its history)", help="e.g. L-004 or just 4"),
        Input("title", "Title", help="e.g. 10 marla house near park, corner"),
        Input("type", "Type", "select", value=core.NO_CHANGE, options=[core.NO_CHANGE] + core.TYPES),
        Input("purpose", "For", "select", value=core.NO_CHANGE, options=[core.NO_CHANGE] + core.PURPOSES),
        Input("city", "City", help="e.g. Lahore"),
        Input("area", "Area or society", help="e.g. DHA Phase 6, Bahria Town, G-11/2"),
        Input("size", "Size", "number"),
        Input("unit", "Size unit", "select", value=core.NO_CHANGE, options=[core.NO_CHANGE] + core.UNITS),
        Input("bedrooms", "Bedrooms", "number"),
        Input("bathrooms", "Bathrooms", "number"),
        Input("price", "Price (Rs; monthly rent for rentals)", help="e.g. 2.5 crore, 85 lakh, 1 crore 20 lakh or 45,000"),
        Input("status", "Status", "select", value=core.NO_CHANGE, options=[core.NO_CHANGE] + core.STATUSES,
              help="A new listing starts as Available unless you choose another"),
        Input("contact", "Owner or contact", help="Name and phone, e.g. Mr Tariq 0300-1234567"),
        Input("note", "Note"),
        Input("date", "Date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("which", "Show", "select", value=core.ACTIVE, options=core.WHICH),
        Input("for", "Show listings for", "select", value=core.FOR_ANY, options=[core.FOR_ANY, core.FOR_SALE, core.FOR_RENT]),
        Input("find", "Find words (title, area, city, contact)"),
        Input("max_price", "Price up to (optional)", help="e.g. 1.5 crore"),
        Input("min_beds", "Bedrooms at least (optional)", "number"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
