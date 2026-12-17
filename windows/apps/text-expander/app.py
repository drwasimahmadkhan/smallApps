"""Text Expander — keep a book of abbreviations and expand them in any text, ready to paste."""
import os
import subprocess
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input


def to_clipboard(text: str) -> bool:
    """Put text on the Windows clipboard with clip.exe (UTF-16 with a BOM keeps Urdu and symbols)."""
    try:
        return subprocess.run(["clip"], input=b"\xff\xfe" + text.encode("utf-16-le"), timeout=10,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def compute(v: dict):
    res = core.run(v, datetime.now())
    if v.get("action") == core.EXPAND and v.get("clip") and os.name == "nt":
        done = to_clipboard(res.expanded)
        res.items.insert(0, ("Clipboard", "the expanded text is ready to paste (Ctrl+V)" if done
                             else "could not be filled; use the Copy button"))
    return res


SPEC = {
    "slug": "text-expander",
    "name": "Text Expander",
    "tagline": "Expand abbreviations into text",
    "button": "Go",
    "inputs": [
        Input("book", "Snippet book (.csv)", "file", value=str(Path.home() / "Documents" / "Snippets.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Snippets are added to the end of this file. Type a new name to start a new book. "
                   "It opens in Excel too"),
        Input("action", "What to do", "select", value=core.EXPAND, options=core.ACTIONS),
        Input("text", "Text to expand", "multiline",
              help="Type or paste text with abbreviations, e.g. 'Please send it to ;addr'"),
        Input("clip", "Put the expanded text on the clipboard", "check", value=True),
        Input("abbr", "Abbreviation", help="For Add or Remove, e.g. ;addr, /sig, brb (2-30 characters, no spaces)"),
        Input("expansion", "Becomes", "multiline",
              help="Several lines are fine. Fill-ins: {date}, {time}, {day}, {month}, {year}"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
