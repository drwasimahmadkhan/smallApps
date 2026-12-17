"""Student Attendance (desktop) — reports from a class attendance sheet kept in Excel (one column per day)."""
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "student-attendance-desktop",
    "name": "Student Attendance (desktop)",
    "tagline": "Attendance with reports",
    "button": "Make report",
    "inputs": [
        Input("sheet", "Attendance sheet (.csv)", "file", value=str(Path.home() / "Documents" / "Class attendance.csv"),
              filetypes=[("CSV sheet", "*.csv"), ("All files", "*.*")],
              help="Columns: Roll No, Name, then one column per day with P, A, L, Lt or H. "
                   "From Excel: Save As, CSV UTF-8. The file is only read"),
        Input("report", "Report", "select", value=core.SUMMARY, options=core.REPORTS),
        Input("month", "Month (if day columns are 1, 2, 3...)", help="e.g. 12-2026 or Dec 2026"),
        Input("limit", "Attendance limit (%)", "number", value="75", help="e.g. 75 for exam eligibility"),
        Input("streak", "Absent days in a row to report", "number", value="3"),
        Input("student", "Student (for One student)", help="Name or roll number"),
        Input("start", "From date (optional)", help="Day first, e.g. 01-12-2026"),
        Input("end", "To date (optional)"),
        Input("leave_rule", "Leave", "select", value=core.LEAVE_RULES[0], options=core.LEAVE_RULES),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
