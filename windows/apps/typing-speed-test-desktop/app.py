"""Typing Speed Test (desktop) — WPM test offline: a timed test on everyday words or your own text, scored as
gross WPM, net WPM and accuracy, with an optional CSV of results."""
import core
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    return core.run(v)


SPEC = {
    "slug": "typing-speed-test-desktop",
    "name": "Typing Speed Test (desktop)",
    "tagline": "WPM test offline",
    "button": "Show",
    "inputs": [
        Input("seconds", "Test length (seconds)", "number", "60", help="15 to 600; one minute is the usual test"),
        Input("source", "Text to type", "select", core.SOURCES[0], core.SOURCES),
        Input("own", "My own text", "multiline", "",
              help="For 'My own text' and for scoring a sample: the text that is to be typed (at most 5,000 characters)"),
        Input("log", "Results file (optional .csv)", "file", "", filetypes=[("CSV results", "*.csv")], new_ok=True,
              help="Each finished test is added as a row; type a new name to start a new file"),
        Input("show", "Show", "select", core.SHOW[0], core.SHOW),
        Input("typed", "Score a typed sample: what was typed", "multiline", "",
              help="Paste what someone typed (for example in Notepad during a timed test)"),
        Input("sample_seconds", "Score a typed sample: time taken (seconds)", "number", "60"),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Start a test",
    "form_button": "Settings / results…",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
