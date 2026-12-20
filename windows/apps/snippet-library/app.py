"""Snippet Library — store, search and copy code snippets offline."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "snippet-library",
    "name": "Snippet Library",
    "tagline": "Store code snippets offline",
    "button": "Go",
    "inputs": [
        Input("book", "Snippet library (.csv)", "file", value=str(Path.home() / "Documents" / "Snippets.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Snippets are added to the end of this file. Type a new name to start a new library"),
        Input("action", "What to do", "select", value=core.SEARCH, options=core.ACTIONS),
        Input("title", "Title", help="e.g. Read a CSV with pandas. To show, replace or remove: the title"),
        Input("language", "Language", help="e.g. Python, SQL, C#. Empty = from the file or guessed. "
                                           "When searching: only this language"),
        Input("tags", "Tags", help="e.g. csv, dates, regex (one word each)"),
        Input("code", "Code", "multiline"),
        Input("source", "Code file (to add from a file)", "file"),
        Input("words", "Search for", help="Words in the title, tags or code; #tag for a tag"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
