"""Batch Print Files — print many documents in the order you choose, one after another."""
import base64
import os
import subprocess
import time

import core
from smallapps_win.spec import Input, fail

NO_PROGRAM = (1155, 1156, 1157)   # no program is set up to print this type (ERROR_NO_ASSOCIATION and friends)
LIST_SCRIPT = ("[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
               "Get-CimInstance Win32_Printer | ForEach-Object { if ($_.Default) { '*' + $_.Name } else { $_.Name } }")


def _need_windows():
    if os.name != "nt":
        fail("Batch Print Files prints through Windows' programs; it works on Windows only.")


class WindowsTools:
    _names = None

    @staticmethod
    def _list():
        if WindowsTools._names is None:
            _need_windows()
            enc = base64.b64encode(LIST_SCRIPT.encode("utf-16-le")).decode("ascii")
            try:
                done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                                      capture_output=True, timeout=60,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                lines = (done.stdout or b"").decode("utf-8", errors="replace").splitlines()
            except (OSError, subprocess.TimeoutExpired):
                lines = []
            WindowsTools._names = [ln.strip() for ln in lines if ln.strip()]
        return WindowsTools._names

    @staticmethod
    def printers():
        return [n.lstrip("*") for n in WindowsTools._list()]

    @staticmethod
    def default_printer():
        return next((n[1:] for n in WindowsTools._list() if n.startswith("*")), "")

    @staticmethod
    def print_file(path, printer):
        _need_windows()
        try:
            if printer:
                os.startfile(str(path), "printto", f'"{printer}"')
            else:
                os.startfile(str(path), "print")
        except OSError as e:
            if getattr(e, "winerror", None) in NO_PROGRAM:
                return ("no program is set up to print this type" +
                        (" to a chosen printer; leave the printer empty to use the default" if printer else ""))
            return e.strerror or str(e)
        return ""

    @staticmethod
    def wait(seconds):
        time.sleep(seconds)


def confirm(v: dict):
    if v.get("dry_run"):
        return None
    docs, copies, _, printer = core.plan(v)
    return core.describe(docs, copies, printer)


def compute(v: dict):
    WindowsTools._names = None
    return core.run(v, WindowsTools)


SPEC = {
    "slug": "batch-print-files",
    "name": "Batch Print Files",
    "tagline": "Print many documents in order",
    "button": "Print",
    "inputs": [
        Input("files", "Files to print", "files",
              filetypes=[("Documents", "*.pdf *.docx *.doc *.xlsx *.xls *.txt *.rtf *.pptx *.jpg *.png"),
                         ("All files", "*.*")]),
        Input("folder", "Or every document in a folder", "folder", help="Top level only; added after the files"),
        Input("order", "Print order", "select", value=core.LISTED, options=core.ORDERS),
        Input("copies", "Copies of each file", "number", value="1", help="1 to 20"),
        Input("pause", "Pause between files (seconds)", "number", value="10",
              help="Gives each file time to reach the queue so the order holds"),
        Input("printer", "Printer", help="Empty = the default printer; or its exact name"),
        Input("dry_run", "Only show the order and page count (do not print)", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
