"""Password Manager (local) — logins kept in one encrypted vault file on this PC (AES-256-GCM, scrypt)."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, datetime.now())


SPEC = {
    "slug": "password-manager-local",
    "name": "Password Manager (local)",
    "tagline": "Encrypted password vault on your PC",
    "button": "Go",
    "inputs": [
        Input("file", "Vault file (.svault)", "file", value=str(Path.home() / "Documents" / "My passwords.svault"),
              filetypes=core.VAULT_TYPES, new_ok=True,
              help="Type a new name to start a new vault. Keep a copy on a USB drive: the app has no online backup"),
        Input("master", "Master password", "password",
              help=f"At least {core.MIN_MASTER} characters for a new vault. It is never saved, and a lost master "
                   "password cannot be recovered"),
        Input("action", "What to do", "select", value=core.LIST, options=core.ACTIONS),
        Input("site", "Site or app", help="For example Gmail, HBL Mobile, Daraz"),
        Input("username", "User name or email", help="Needed when you keep two logins for the same site"),
        Input("password", "Password for this login", "password",
              help="Leave empty with the tick below to make one; leave empty when changing other details to keep it"),
        Input("generate", "Make a strong password for me (when the box above is empty)", "check", value=False),
        Input("length", "Length of a made password", "number", value=20),
        Input("symbols", "Use symbols in a made password", "check", value=True),
        Input("url", "Web address (optional)"),
        Input("notes", "Notes (optional, e.g. security questions)", "multiline"),
        Input("replace", "Replace the login with this site and user name", "check", value=False),
        Input("sure", "Yes, delete it", "check", value=False),
        Input("words", "Search for"),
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
