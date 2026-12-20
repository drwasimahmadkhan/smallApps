"""Class Timetable Generator — a weekly timetable with no clashes for teachers, classes or shared rooms."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "class-timetable-generator",
    "name": "Class Timetable Generator",
    "tagline": "Teachers and rooms timetable",
    "button": "Make timetable",
    "inputs": [
        Input("lessons", "Lessons", "multiline",
              value="9A | Maths | Mr Ali | 6\n9A | English | Ms Hina | 5\n9A | Chemistry | Ms Sana | 4 | Science Lab\n"
                    "9B | Maths | Mr Ali | 6\n9B | English | Ms Hina | 5\n9B | Chemistry | Ms Sana | 4 | Science Lab",
              help="One per line: Class | Subject | Teacher | Periods a week, and | Room for a shared room or lab"),
        Input("week", "School week", "select", value="Monday to Friday", options=list(core.WEEKS)),
        Input("periods", "Periods a day", "number", value="6"),
        Input("unavailable", "Teachers not available", "multiline",
              help="Optional, one per line: Teacher | Fri, or Teacher | Mon 1-3, Wed 6"),
        Input("view", "Show", "select", value=core.VIEWS[0], options=core.VIEWS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
