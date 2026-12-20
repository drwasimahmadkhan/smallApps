"""Unit Converter (desktop) — offline conversion of length, area (marla, kanal, acre), weight (tola, maund) and more."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "unit-converter-desktop",
    "name": "Unit Converter (desktop)",
    "tagline": "Offline unit conversion",
    "button": "Convert",
    "inputs": [
        Input("value", "Value", "number", value="1", help="e.g. 5, 1,250.5 or 2.5e6"),
        Input("from", "From", "select", value="Area: kanal", options=core.CHOICES),
        Input("to", "To", "select", value="Area: square foot (sq ft)", options=core.CHOICES),
        Input("marla", "Size of a marla", "select", value=next(iter(core.MARLA_SIZES)), options=list(core.MARLA_SIZES),
              help="Land and plot sizes only. Check which one your scheme or record uses"),
        Input("digits", "Significant digits", "number", value="6", help="1 to 15"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
