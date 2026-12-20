"""World Clock (desktop) — several time zones at once: live clocks, and a meeting time converted to every city."""
from datetime import datetime, timezone

import core
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    return core.convert(v.get("when", ""), v.get("from_city", "Karachi"), v.get("cities", ""),
                        v.get("hours", ""), v.get("style", core.FMT24), now_utc=datetime.now(timezone.utc))


SPEC = {
    "slug": "world-clock-desktop",
    "name": "World Clock (desktop)",
    "tagline": "Several time zones at once",
    "button": "Convert",
    "inputs": [
        Input("from_city", "Your city", "select", "Karachi", core.CITY_NAMES,
              help="The live window shows this city large. Pakistan is Karachi (one time zone, UTC+5)"),
        Input("cities", "Other cities (one per line)", "multiline", "London\nNew York\nDubai\nRiyadh\nSydney",
              help="City or country names, e.g. Jeddah, Toronto, India, UK. Summer time (DST) is applied by date"),
        Input("when", "Meeting time in your city", "text", "",
              help="e.g. 2026-12-18 15:00 or 18-12-2026 3:00 pm. Empty = now"),
        Input("hours", "Working hours", "text", "09:00-17:00", help="Cities outside these hours are marked"),
        Input("style", "Clock", "select", core.FMT24, [core.FMT24, core.FMT12]),
    ],
    "compute": compute,
    "live": core.make_view,
    "live_button": "Show live clocks",
    "start": "live",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
