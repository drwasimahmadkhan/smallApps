"""Study Planner (desktop) — a day-by-day study and revision plan that finishes every subject before its exam."""
from datetime import date

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "study-planner-desktop",
    "name": "Study Planner (desktop)",
    "tagline": "Subjects and revision plan",
    "button": "Make plan",
    "inputs": [
        Input("subjects", "Subjects", "multiline",
              value="Mathematics | 08-03-2027 | 30\nPhysics | 11-03-2027 | 24\nEnglish | 15-03-2027 | 10",
              help="One per line: Subject | Exam date | Hours of study still needed (half hours allowed)"),
        Input("start", "Start date", help="Day first, e.g. 01-02-2027. Empty = today"),
        Input("hours", "Study hours a day", "number", value="4"),
        Input("revision", "Revision days before each exam", "number", value="1",
              help="These days are kept for revising that subject only"),
        Input("off", "Days off", value="Sunday", help="Weekdays and/or dates, e.g. Fri, Sun, 23-03-2027. none = no days off"),
        Input("cap", "Most hours of one subject a day", help="Optional, e.g. 2, to mix subjects each day"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
