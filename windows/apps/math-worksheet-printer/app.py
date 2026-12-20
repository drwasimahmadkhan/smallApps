"""Math Worksheet Printer — printable arithmetic practice sheets with an answer key."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "math-worksheet-printer",
    "name": "Math Worksheet Printer",
    "tagline": "Printable arithmetic sheets",
    "button": "Make sheet",
    "inputs": [
        Input("op", "Operation", "select", value=core.OPS[0], options=core.OPS),
        Input("first", "First numbers (from-to)", value="10-99",
              help="e.g. 10-99. For division these are the answers (quotients)"),
        Input("second", "Second numbers (from-to)", value="1-9", help="e.g. 1-9. For division these are the divisors"),
        Input("count", "Number of problems", "number", value="30"),
        Input("layout", "Layout", "select", value=core.LAYOUTS[0], options=core.LAYOUTS),
        Input("negatives", "Allow negative answers in subtraction", "check", value=False),
        Input("seed", "Sheet number", value="1", help="The same number makes the same sheet; change it for new problems"),
        Input("title", "Title", value="Maths practice"),
        Input("key", "Add an answer key page", "check", value=True),
        Input("out", "Save PDF as", "savefile", filetypes=core.PDF_TYPES,
              help="Empty = Worksheet <number>.pdf in Documents. An existing file is never overwritten"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
