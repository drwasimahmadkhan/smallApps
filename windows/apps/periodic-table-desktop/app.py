"""Periodic Table (desktop) — every element with its details, a molar mass calculator and element lists."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "periodic-table-desktop",
    "name": "Periodic Table (desktop)",
    "tagline": "Elements with details",
    "button": "Show",
    "inputs": [
        Input("action", "What to do", "select", value=core.ACTIONS[0], options=core.ACTIONS),
        Input("element", "Element", value="Fe", help="Symbol (Fe), name (iron) or atomic number (26)"),
        Input("formula", "Formula (for molar mass)", value="CuSO4·5H2O",
              help="e.g. H2SO4, Ca(OH)2, K4[Fe(CN)6], CuSO4·5H2O (a dot or * for water of crystallisation)"),
        Input("grams", "Mass in grams (optional)", "number", help="Also works out moles and number of particles"),
        Input("list", "Which elements to list", "select", value=core.LISTS[0], options=core.LISTS),
        Input("list_number", "Group or period number", "number", help="For 'A group' (1-18) or 'A period' (1-7)"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
