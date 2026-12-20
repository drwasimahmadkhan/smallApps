"""Marks Sheet Calculator — totals, percentages, grades and positions from marks pasted from Excel."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "marks-sheet-calculator",
    "name": "Marks Sheet Calculator",
    "tagline": "Totals, grades and positions",
    "button": "Calculate",
    "inputs": [
        Input("marks", "Marks (paste from Excel)", "multiline",
              value="Roll No\tName\tEnglish\tUrdu\tMaths\n1\tAli Raza\t80\t45\t30\n2\tSara Khan\t90\t60\t85\n",
              help="First row: column names (Name, then one column per subject; Roll No or Class are kept as "
                   "they are). One row per student. A = absent"),
        Input("totals", "Total marks", value="100", help="One number for every subject, or e.g. 100, Urdu 75"),
        Input("pass_pct", "Pass mark (% of each subject)", "number", value="33"),
        Input("scale", "Grade scale (grade and lowest %)", value=core.DEFAULT_SCALE, help="Below the lowest = F"),
        Input("ties", "Equal marks get", "select", value=core.TIES[0], options=core.TIES),
        Input("who", "Positions for", "select", value=core.WHO[0], options=core.WHO),
        Input("view", "Show", "select", value=core.VIEWS[0], options=core.VIEWS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
