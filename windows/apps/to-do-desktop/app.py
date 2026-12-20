"""To-Do Desktop — simple tasks with due dates, repeats and reminders, kept in a CSV file."""
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, datetime.now())


SPEC = {
    "slug": "to-do-desktop",
    "name": "To-Do Desktop",
    "tagline": "Simple tasks with reminders",
    "button": "Go",
    "inputs": [
        Input("book", "Task list file (.csv)", "file", value=str(Path.home() / "Documents" / "To-do.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Each change is added to the end of this file; old rows are never changed. "
                   "Type a new name to start a new list. It opens in Excel too"),
        Input("action", "What to do", "select", value=core.SHOW, options=core.ACTIONS),
        Input("task", "Task", help="For Mark done, Move or Remove: the task's name as in the list"),
        Input("due", "Due date", help="Day first, e.g. 20-12-2026, or today / tomorrow. Empty = no date"),
        Input("time", "Time (optional)", help="e.g. 17:30 or 5:30 pm; after this time the task counts as overdue"),
        Input("repeat", "Repeat", "select", value=core.ONCE, options=core.REPEATS),
        Input("remind", "Remind me (days before)", "number", value="1",
              help="0 = only on the day. The task shows under Reminders from then on"),
        Input("priority", "Priority", "select", value="Normal", options=core.PRIORITIES),
        Input("note", "Note"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
