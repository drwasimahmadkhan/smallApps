"""Lecture Notes Organizer — lecture notes as files, a folder per subject, sorted by date, searchable."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "lecture-notes-organizer",
    "name": "Lecture Notes Organizer",
    "tagline": "Notes by subject and date",
    "button": "Go",
    "inputs": [
        Input("folder", "Notes folder", "folder", value=str(Path.home() / "Documents" / "Lecture notes"),
              help="Made when you add the first note. One folder per subject inside it. Word files, PDFs and photos you put there are listed too"),
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("subject", "Subject", help="e.g. Physics, Islamiat, Accounting. Empty = all (for List)"),
        Input("topic", "Lecture topic (to add)", help="e.g. Newton's laws of motion"),
        Input("date", "Lecture date", help="Day first, e.g. 16-12-2026. Empty = today"),
        Input("teacher", "Teacher (optional)"),
        Input("text", "Note (to add)", "multiline"),
        Input("start", "From date (optional)", help="To list or revise only part of the term"),
        Input("end", "To date (optional)"),
        Input("find", "Find words (optional)", help="Searches topics and the text of .md, .txt and .docx notes"),
        Input("save", "Save the revision sheet as a file", "check", value=False),
        Input("save_to", "Save revision sheet to (optional)", "savefile", filetypes=[("Text", "*.txt"), ("Markdown", "*.md")],
              help="Empty = the Revision sheets folder inside the notes folder. Nothing is ever replaced"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
