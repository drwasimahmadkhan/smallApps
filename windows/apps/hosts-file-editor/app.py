"""Hosts File Editor — add, block, switch off and remove hosts entries, with a backup before every save."""
import os
import subprocess
from datetime import datetime

import core
from smallapps_win.spec import Input


def default_path() -> str:
    if os.name == "nt":
        return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "drivers", "etc", "hosts")
    return "/etc/hosts"


def confirm(v: dict):
    if v.get("action") in core.CHANGES and not v.get("preview"):
        return ("Change the hosts file?\n\nA backup copy of the current file is saved next to it first. "
                "Windows asks for administrator rights to change this file.")
    return None


def compute(v: dict):
    res = core.run(v, datetime.now())
    saved = any(k == "Backup of the old file" for k, _ in res.items)
    if saved and v.get("flush") and os.name == "nt":
        try:
            done = subprocess.run(["ipconfig", "/flushdns"], capture_output=True, timeout=20,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            done = False
        res.items.append(("DNS cache", "cleared" if done else "could not be cleared; run ipconfig /flushdns"))
    return res


SPEC = {
    "slug": "hosts-file-editor",
    "name": "Hosts File Editor",
    "tagline": "Edit hosts entries safely",
    "button": "Go",
    "inputs": [
        Input("path", "Hosts file", "file", value=default_path(), filetypes=[("Hosts file", "hosts*"), ("All files", "*.*")],
              help="Windows keeps it in C:\\Windows\\System32\\drivers\\etc. Saving needs 'Run as administrator'"),
        Input("action", "What to do", "select", value=core.SHOW, options=core.ACTIONS),
        Input("names", "Host names", "multiline",
              help="One per line or with spaces, e.g. myshop.local. For blocking, a pasted web address works too; "
                   "www. is added for you"),
        Input("ip", "Points to IP address", value="127.0.0.1",
              help="For 'Add or change': 127.0.0.1 = this computer, or a LAN address like 192.168.1.20"),
        Input("comment", "Note (optional)", help="Saved after the entry as # note"),
        Input("preview", "Only preview, do not save", "check", value=False),
        Input("flush", "Clear the DNS cache after saving", "check", value=True),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
