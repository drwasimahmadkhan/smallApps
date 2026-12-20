"""Unit Circle Trainer — practise the exact sin, cos and tan (and sec, csc, cot) of the unit-circle angles."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "unit-circle-trainer",
    "name": "Unit Circle Trainer",
    "tagline": "Practise trig values",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.NEW, options=core.ACTIONS),
        Input("quiz", "Quiz number", "number", value=1,
              help="The same number gives the same questions, so a class can share a quiz"),
        Input("count", "Number of questions", "number", value=10, help=f"1 to {core.MAX_QUESTIONS}"),
        Input("funcs", "Functions", "select", value=core.SCT, options=list(core.FUNC_SETS)),
        Input("form", "Angles in", "select", value=core.DEG, options=core.FORMS),
        Input("answers", "Answers (one per line, in order)", "multiline",
              help="Like 1/2, -sqrt3/2, 2/sqrt3, \u221a2/2 or undefined. A decimal within 0.005 counts too"),
        Input("angle", "Angle to explain", value="210", help="Degrees (210, -30, 390) or radians (7pi/6, 1.2 rad)"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
