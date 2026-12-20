"""Timestamp Converter — Unix epoch numbers to dates and dates back to epoch numbers."""
import time

import core
from smallapps_win.spec import Input, Result


def compute(v: dict, now_ns: int | None = None) -> Result:
    now = time.time_ns() if now_ns is None else now_ns
    rows, zone = core.convert((v["values"] or "").splitlines(), v["unit"], v["zone"], v["order"], now)
    first = rows[0]
    items = [("Unix seconds", first[2]), ("Unix milliseconds", first[3]), ("UTC", first[4]),
             (f"In {zone}", f"{first[5]} ({first[6]})"), ("From now", first[9]),
             ("Excel date number", first[7]), ("Windows FILETIME", first[8])]
    if len(rows) > 1:
        items.insert(0, ("Lines converted", str(len(rows))))
    notes = [f'The first line was read as a {first[1]}.' if first[1] == "date" else
             f"The first line was read as {first[1]}."]
    if v["unit"] == "Auto" and any(r[1].startswith("Unix") for r in rows):
        notes.append("Auto reads numbers of up to 11 digits as seconds, up to 14 as milliseconds, up to 17 as "
                     "microseconds and longer ones as nanoseconds; choose the unit if that is wrong.")
    notes.append("Dates typed without an offset are read in the chosen time zone. Unix time ignores leap seconds, "
                 "as every computer does.")
    return Result(items=items,
                  columns=["Input", "Read as", "Unix seconds", "Unix ms", "UTC", "In the zone", "Day",
                           "Excel date", "FILETIME", "From now"],
                  rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "timestamp-converter",
    "name": "Timestamp Converter",
    "tagline": "Epoch to date and back",
    "button": "Convert",
    "inputs": [
        Input("values", "Timestamps or dates, one per line", "multiline",
              help="1700000000, 1700000000123, 2026-12-17 14:30, 2026-12-17T09:30:00Z, 17/12/2026 2:30 PM, 17 Dec 2026"),
        Input("unit", "Numbers are in", "select", value="Auto", options=core.UNITS),
        Input("zone", "Time zone (offset from UTC)", value="+05:00",
              help="+05:00 is Pakistan (no summer time). Also UTC, -04:00, +05:30, or local for this computer's zone"),
        Input("order", "Dates written with slashes are", "select", value=core.ORDERS[0], options=core.ORDERS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
