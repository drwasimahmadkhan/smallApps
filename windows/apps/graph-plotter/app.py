"""Graph Plotter — plot functions of x, with their zeros, lowest and highest points and a value table."""
import os
from pathlib import Path

import core
from smallapps_win.files import output_file
from smallapps_win.spec import Input


def default_picture() -> Path:
    pics = Path.home() / "Pictures"
    return (pics if pics.is_dir() else Path.home()) / "Graph.png"


def compute(v: dict):
    core.function_lines(v.get("functions"))   # a clear message before anything is written
    core.window(v)
    out = output_file(v["out"], default_picture(), ".png") if str(v.get("out") or "").strip() else None
    res = core.analyse(v, out)
    if res.saved and v.get("open") and os.name == "nt":
        try:
            os.startfile(res.saved)  # shows the graph in the Photos app
        except OSError:
            res.note += " The picture could not be opened automatically; open it from the folder."
    return res


SPEC = {
    "slug": "graph-plotter",
    "name": "Graph Plotter",
    "tagline": "Plot functions of x",
    "button": "Plot",
    "inputs": [
        Input("functions", "Functions of x (one per line, up to 4)", "multiline", value="x^2 - 4\n2sin(x)",
              help="Write them as in a book: 2x^2 - 3x + 1, sin(x), 1/(x-1), sqrt(4 - x^2), abs(x), e^x, ln(x), "
                   "log(x) (base 10), pi. Use ^ for powers"),
        Input("x_from", "x from", "number", value="-5"),
        Input("x_to", "x to", "number", value="5"),
        Input("y_from", "y from", "number", help="Leave both y boxes empty to fit the curves automatically"),
        Input("y_to", "y to", "number"),
        Input("angles", "Angles for sin, cos, tan", "select", value=core.ANGLES[0], options=core.ANGLES),
        Input("step", "Table step", "number", help="Gap between x values in the table. Empty = about 10 rows"),
        Input("out", "Save the graph as (.png)", "savefile", value=str(default_picture()),
              filetypes=[("PNG picture", "*.png")],
              help="An existing picture is never replaced; a new name like Graph (2).png is used. "
                   "Empty = no picture, only the results"),
        Input("open", "Open the picture when done", "check", value=True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
