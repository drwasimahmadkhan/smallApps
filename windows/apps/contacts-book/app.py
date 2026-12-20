"""Contacts Book — an offline address book kept in a CSV file, with birthdays and vCard export."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


def confirm(v: dict):
    if v.get("action") == core.DELETE and str(v.get("name") or "").strip():
        return f"Delete {str(v.get('name')).strip()} from the contacts book?"
    return None


SPEC = {
    "slug": "contacts-book",
    "name": "Contacts Book",
    "tagline": "Offline address book",
    "button": "Go",
    "inputs": [
        Input("book", "Contacts file (.csv)", "file", value=str(Path.home() / "Documents" / "Contacts.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Changes are added to the end of this file; old rows are never changed. Type a new name to start "
                   "a new book. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.FIND, options=core.ACTIONS),
        Input("find", "Search", help="Any part of a name, number, city, group or note. Empty = everyone. "
                                     "Also picks who is exported"),
        Input("name", "Name", help="For Add, Change or Delete, e.g. Ahmed Raza (plumber)"),
        Input("phone", "Phone", help="e.g. 0300-1234567 or +44 20 7946 0000"),
        Input("phone2", "Phone 2", help="Optional second number (home or office)"),
        Input("email", "Email"),
        Input("address", "Address", help="e.g. House 12, Street 4, Gulberg III"),
        Input("city", "City", help="e.g. Lahore"),
        Input("group", "Group", help="e.g. Family, Work, School, Services. With Search or Export: only this group"),
        Input("birthday", "Birthday", help="Day first, e.g. 16-12 or 16-12-1990"),
        Input("note", "Note"),
        Input("new_name", "Rename to", help="Only with Change a contact. With Change, empty boxes keep the old "
                                            "details and - empties a box"),
        Input("days", "Birthdays in the next (days)", "number", value="30"),
        Input("vcf", "Export to (.vcf)", "savefile", filetypes=core.VCF_TYPES,
              help="Empty = next to the contacts file. An existing file is never overwritten"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
