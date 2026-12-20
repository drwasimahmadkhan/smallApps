"""Notes to Text Exporter — notes exported from OneNote, Evernote or Google Keep, saved as plain .txt files."""
import core
from smallapps_win.spec import Input

NOTE_FILES = [("Note files", "*.docx *.mht *.mhtml *.htm *.html *.enex *.json"), ("All files", "*.*")]


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "notes-to-text-exporter",
    "name": "Notes to Text Exporter",
    "tagline": "Export OneNote-like notes to text files",
    "button": "Export",
    "inputs": [
        Input("files", "Note files", "files", filetypes=NOTE_FILES,
              help="OneNote pages exported as Word (.docx) or Single File Web Page (.mht), web pages, "
                   "Evernote .enex, Google Keep .json from Google Takeout"),
        Input("folder", "Or a folder of them (subfolders too)", "folder",
              help="e.g. the Keep folder of a Google Takeout download"),
        Input("mode", "Save as", "select", value=core.EACH, options=core.MODES),
        Input("encoding", "Text encoding", "select", value=next(iter(core.ENCODINGS)), options=list(core.ENCODINGS)),
        Input("endings", "Line endings", "select", value="Windows (CRLF)", options=list(core.ENDINGS)),
        Input("header", "Put the title, date and tags at the top of each file", "check", value=True),
        Input("set_date", "Give each file the note's own date", "check", value=True),
        Input("with_bin", "Include Google Keep notes in the bin", "check", value=False),
        Input("out", "Save into folder (empty = next to the notes)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
