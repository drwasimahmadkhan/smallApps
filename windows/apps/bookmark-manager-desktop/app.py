"""Bookmark Manager (desktop) — keep links offline in folders with tags, search them, import and export browser bookmarks."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "bookmark-manager-desktop",
    "name": "Bookmark Manager (desktop)",
    "tagline": "Organise links offline",
    "button": "Go",
    "inputs": [
        Input("book", "Bookmark book (.csv)", "file", value=str(Path.home() / "Documents" / "Bookmarks.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Links are added to the end of this file. Type a new name to start a new book"),
        Input("action", "What to do", "select", value=core.SEARCH, options=core.ACTIONS),
        Input("url", "Link (web address)", help="Paste from the browser's address bar. To change or remove: the link"),
        Input("title", "Title", help="Empty = made from the address"),
        Input("folder", "Folder", help="e.g. Work/Clients. When searching: only this folder and the ones inside it"),
        Input("tags", "Tags", help="e.g. recipes, urdu, tax (one word each)"),
        Input("note", "Note"),
        Input("words", "Search for", help="Words in the title, address, folder, tags or note; #tag for a tag"),
        Input("import_file", "Browser bookmarks file to import (.html)", "file", filetypes=core.HTML_TYPES,
              help="In Chrome or Edge: Bookmarks > Bookmark manager > Export bookmarks"),
        Input("export_file", "Export to (.html)", "savefile", filetypes=core.HTML_TYPES,
              help="Empty = next to the book. An existing file is never replaced"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
