"""Sticky Notes — desktop sticky notes that persist: a note window that saves as you type, plus search and export."""
import core
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    return core.find(v.get("words", ""), v.get("file", ""), v.get("sort", core.SORTS[0]), v.get("export", ""))


SPEC = {
    "slug": "sticky-notes",
    "name": "Sticky Notes",
    "tagline": "Desktop sticky notes that persist",
    "button": "Search notes",
    "inputs": [
        Input("words", "Search for", "text", "", help="Notes that contain every word. Empty = all notes"),
        Input("sort", "Order", "select", core.SORTS[0], core.SORTS),
        Input("export", "Export the notes found to (optional)", "savefile", "",
              filetypes=[("Text", "*.txt"), ("CSV for Excel", "*.csv")],
              help="A new .txt or .csv file; an existing file is never replaced"),
        Input("file", "Notes file", "file", "", filetypes=[("Sticky notes", "*.json")],
              help="Empty = the notes this app saves (in your AppData folder)"),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Open note window",
    "form_button": "Search / export…",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
