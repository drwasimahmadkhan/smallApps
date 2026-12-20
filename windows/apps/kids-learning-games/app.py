"""Kids Learning Games — counting and alphabet games: counting, sums and English and Urdu letter games with three
big answer buttons, no ads, no network and no clock; plus printable worksheets with an answer key."""
import core
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    return core.worksheet(v)


SPEC = {
    "slug": "kids-learning-games",
    "name": "Kids Learning Games",
    "tagline": "Counting and alphabet games",
    "button": "Make a worksheet",
    "inputs": [
        Input("game", "Game", "select", core.GAMES[0], core.GAMES),
        Input("top", "Biggest number (counting and sums)", "number", "10", help="5 to 20"),
        Input("count", "Worksheet: questions", "number", "10", help="1 to 50"),
        Input("seed", "Worksheet number (optional)", "text", "",
              help="Empty = new questions. Type a number to get the same worksheet again"),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Play",
    "form_button": "Choose a game…",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
