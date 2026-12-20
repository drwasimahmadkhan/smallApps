"""School Result Processor — marks entered subject by subject, then the class result and subject analysis."""
from pathlib import Path

import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "school-result-processor",
    "name": "School Result Processor",
    "tagline": "Marks entry and results",
    "button": "Go",
    "inputs": [
        Input("book", "Marks book file (.csv)", "file", value=str(Path.home() / "Documents" / "Marks book.csv"),
              filetypes=core.CSV_TYPES,
              help="Marks are added to the end of this file. One book can hold many exams and classes"),
        Input("action", "What to do", "select", value=core.RESULT, options=core.ACTIONS),
        Input("exam", "Exam", value="Annual Examination 2026"),
        Input("class", "Class", help="e.g. 8-A"),
        Input("subject", "Subject (marks entry)", help="e.g. Mathematics"),
        Input("total", "Total marks of the subject", "number", value="100"),
        Input("marks", "Marks (one student per line)", "multiline",
              help="Roll | Name | Marks, e.g. 12 | Ali Raza | 67. A = absent. The name can be left out once known. "
                   "Pasting two or three columns from Excel works too"),
        Input("replace", "Replace marks already entered", "check", value=False),
        Input("pass_pct", "Pass mark (% of each subject)", "number", value="33"),
        Input("scale", "Grade scale (grade and lowest %)", value=core.DEFAULT_SCALE, help="Below the lowest = F"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
