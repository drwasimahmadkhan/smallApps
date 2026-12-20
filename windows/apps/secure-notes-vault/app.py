"""Secure Notes Vault — notes in notebooks, with tags and earlier versions, in one file locked with a master password."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, datetime.now())


SPEC = {
    "slug": "secure-notes-vault",
    "name": "Secure Notes Vault",
    "tagline": "Encrypted notes with a master password",
    "button": "Go",
    "inputs": [
        Input("file", "Vault file (.snv)", "file", value=str(Path.home() / "Documents" / "My notes vault.snv"),
              filetypes=core.VAULT_TYPES, new_ok=True,
              help="Type a new name to start a new vault. Keep a copy on a USB drive: there is no online backup"),
        Input("master", "Master password", "password",
              help=f"At least {core.MIN_MASTER} characters for a new vault. It is never saved, and a lost master "
                   "password cannot be recovered"),
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("title", "Note title"),
        Input("text", "Note text", "multiline"),
        Input("notebook", "Notebook", help="e.g. Bank, Family, Work. Empty = General for a new note, unchanged "
                                           "for an edit, all notebooks for List"),
        Input("tags", "Tags (comma separated)", help="e.g. tax, 2026. With List: show only notes with these tags. "
                                                     "Empty keeps a note's tags; - clears them"),
        Input("pin", "Pin", "select", value=core.KEEP, options=core.PIN_CHOICES),
        Input("replace", "Replace the note with this title (old text is kept as a version)", "check", value=False),
        Input("version", "Version number (to restore)", "number", value=1),
        Input("words", "Search for"),
        Input("import_files", "Text files to import (.txt, .md)", "files",
              filetypes=[("Text notes", "*.txt *.md"), ("All files", "*.*")],
              help="Each file becomes a note. The original files are not changed or deleted"),
        Input("sure", "Yes, delete it", "check", value=False),
        Input("master2", "Master password again (new vault) or new master password", "password",
              help="Starting a vault: the same master password again. Changing it: the new master password"),
        Input("master3", "New master password again (to change it)", "password"),
    ],
    "compute": compute,
    "confirm": core.confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
