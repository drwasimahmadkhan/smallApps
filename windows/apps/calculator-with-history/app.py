"""Calculator with History — a desk calculator whose tape of lines and answers can be saved and read back."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, datetime.now())


SPEC = {
    "slug": "calculator-with-history",
    "name": "Calculator with History",
    "tagline": "Calculator that keeps a tape",
    "button": "Calculate",
    "inputs": [
        Input("lines", "Calculations (one per line)", "multiline", value="Rent: 25,000\nBills: 8,400\nFood: 30,000\n- 10%\ntotal",
              help="A line starting with + - x / ^ carries on from the line above, like a desk calculator's tape. "
                   "Use 200 + 10%, sqrt(16), ans (the answer above), total, and labels like Rent: 25,000. "
                   "Write a negative number on a new line in brackets: (-5)"),
        Input("action", "What to do", "select", value=core.CALC, options=core.ACTIONS),
        Input("decimals", "Decimals to show", "number", value="2", help="0 to 10. Working is exact; only answers are rounded"),
        Input("grouping", "Digit grouping", "select", value=core.GROUPINGS[0], options=core.GROUPINGS),
        Input("tape", "Tape file (.txt)", "file", value=str(Path.home() / "Documents" / "Calculator tape.txt"),
              filetypes=core.TAPE_TYPES, new_ok=True,
              help="Saved calculations are added to the end of this file with the date and time"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
