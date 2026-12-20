"""Password-protected Notes — titled notes kept in one file locked with a password (AES-256-GCM)."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, datetime.now())


SPEC = {
    "slug": "password-protected-notes",
    "name": "Password-protected Notes",
    "tagline": "Encrypted notes file",
    "button": "Go",
    "inputs": [
        Input("file", "Notes file (.snotes)", "file", value=str(Path.home() / "Documents" / "My notes.snotes"),
              filetypes=core.NOTES_TYPES, new_ok=True,
              help="Type a new name to start a new notes file. Keep a copy of it somewhere safe"),
        Input("password", "Password", "password", help=f"At least {core.MIN_PASSWORD} characters for a new file. "
                                                       "A lost password cannot be recovered"),
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("title", "Note title"),
        Input("text", "Note text", "multiline"),
        Input("replace", "Replace the note with this title", "check", value=False),
        Input("sure", "Yes, delete it", "check", value=False),
        Input("words", "Search for"),
        Input("confirm", "Password again (new file) or new password", "password",
              help="Starting a file: the same password again. Changing the password: the new password"),
        Input("confirm2", "New password again (to change it)", "password"),
    ],
    "compute": compute,
    "confirm": core.confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
