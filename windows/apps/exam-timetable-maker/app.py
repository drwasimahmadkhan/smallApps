"""Exam Timetable Maker — a date sheet with no clashes for any class."""
from datetime import date

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v, date.today())


SPEC = {
    "slug": "exam-timetable-maker",
    "name": "Exam Timetable Maker",
    "tagline": "Exam schedule without clashes",
    "button": "Make date sheet",
    "inputs": [
        Input("papers", "Papers", "multiline",
              value="Mathematics | 9A, 9B, 10A\nEnglish | 9A, 9B, 10A\nPhysics | 9A, 10A\nBiology | 9B\n"
                    "Urdu | 9A, 9B, 10A\nComputer Science | 10A",
              help="One per line: Subject | Classes that sit it. Add | date to fix a paper to a day"),
        Input("start", "First exam day", help="Day first, e.g. 01-03-2027. Empty = today"),
        Input("per_day", "Papers a day for one class", "select", value=core.PER_DAY[0], options=core.PER_DAY),
        Input("rest", "Free days between a class's exams", "number", value="0",
              help="0 = a class may have papers on back-to-back days"),
        Input("cap", "Most papers in one session", help="Optional hall or staff limit, e.g. 3"),
        Input("off", "Days off", value="Sunday", help="Weekdays and/or dates, e.g. Sun, 23-03-2027. none = no days off"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
