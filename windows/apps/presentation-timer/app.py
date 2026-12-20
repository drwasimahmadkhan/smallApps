"""Presentation Timer — speaker timer with warnings: a per-slide plan and a big live timer."""
import core
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    return core.plan(v.get("slot"), v.get("slides"), v.get("qa"), v.get("warn1"), v.get("warn2"))


SPEC = {
    "slug": "presentation-timer",
    "name": "Presentation Timer",
    "tagline": "Speaker timer with warnings",
    "button": "Plan slides",
    "inputs": [
        Input("slot", "Time slot (minutes)", "number", "20", help="All the time you have, questions included"),
        Input("slides", "Number of slides", "number", "15"),
        Input("qa", "Questions at the end (minutes)", "number", "5", help="0 for none"),
        Input("warn1", "First warning (minutes of talk left)", "number", "5", help="The timer turns amber; 0 = off"),
        Input("warn2", "Final warning (minutes of talk left)", "number", "1", help="The timer turns red; 0 = off"),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Start speaker timer",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
