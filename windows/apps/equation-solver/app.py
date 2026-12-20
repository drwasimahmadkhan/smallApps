"""Equation Solver — linear systems and quadratic equations, typed as they are written."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "equation-solver",
    "name": "Equation Solver",
    "tagline": "Linear systems and quadratics",
    "button": "Solve",
    "inputs": [
        Input("mode", "Type of equation", "select", value=core.MODES[0], options=core.MODES),
        Input("equations", "Equations", "multiline", value="2x + 3y = 13\nx - y = -1",
              help="One per line. Linear: 2x + 3y = 13, x/2 - z = 4. Quadratic: x^2 - 5x + 6 = 0 (x² works too)"),
        Input("places", "Decimal places", "number", value="6", help="0 to 12; exact fractions are shown as well"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
