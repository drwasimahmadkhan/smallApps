"""Matrix Solver — matrix operations and linear equations with exact fractions."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "matrix-solver",
    "name": "Matrix Solver",
    "tagline": "Matrix operations and equations",
    "button": "Calculate",
    "inputs": [
        Input("op", "Operation", "select", value=core.OPERATIONS[5], options=core.OPERATIONS),
        Input("a", "Matrix A", "multiline", value="2 1 -1\n-3 -1 2\n-2 1 2",
              help="One row per line; numbers separated by spaces, commas or tabs. 3/4 and -2.5 work too"),
        Input("b", "Matrix B", "multiline", value="8\n-11\n-3",
              help="For A + B, A - B, A x B, and Solve (one column per right-hand side)"),
        Input("k", "k or n", value="2", help="The number k for k x A, or the whole power n (negative = inverse power)"),
        Input("show", "Show numbers as", "select", value=core.SHOW[0], options=core.SHOW),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
