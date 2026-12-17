"""UUID and Token Generator — UUIDs, ULIDs, NanoIDs and random tokens made offline, and existing IDs explained."""
import time

import core
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict, now_ms: int | None = None) -> Result:
    kind = v["kind"]
    if kind not in core.KINDS:
        fail("Choose what to generate.")
    if v["style"] not in core.STYLES:
        fail("Choose how to write the UUIDs.")
    count = number(v["count"], "How many", integer=True, minimum=1, maximum=core.MAX_COUNT)
    length = number(v["length"], "Length", integer=True, minimum=1, maximum=1024)
    names = (v["names"] or "").splitlines()
    t = core.parse_time(v["time"], int(time.time() * 1000) if now_ms is None else now_ms)
    rows = core.generate(kind, count, length, names, v["namespace"], v["style"], t)
    if kind == core.KINDS[8]:
        return Result(items=[("IDs read", str(len(rows))), ("First", rows[0][2]),
                             ("Time inside the first", rows[0][3] or "none (this kind holds no time)")],
                      columns=["#", "ID", "What it is", "Made at (UTC)"], rows=rows,
                      note="v1, v6 and v7 UUIDs and ULIDs carry the time they were made; v3, v4 and v5 do not.")
    notes = ["Made with the operating system's secure random generator; nothing is saved or sent."]
    if kind in (core.KINDS[2], core.KINDS[3]):
        notes = ["The same namespace and name always give the same UUID, so these are not secret. "
                 "Use a v4 UUID or a token for anything that must not be guessed."]
    elif kind in (core.KINDS[1], core.KINDS[4]):
        notes.append("These IDs start with the time, so they sort in the order they were made but show when "
                     "they were made. Do not use them as secrets.")
    elif kind in (core.KINDS[6], core.KINDS[7]):
        notes.append("Tokens are secrets: keep them out of e-mail, chat and screenshots.")
    return Result(items=[("Made", f"{len(rows)} × {kind}"), ("Example", rows[0][1]),
                         ("Random bits in each", core.bits_of_randomness(kind, length)),
                         ("Characters in each", str(len(rows[0][1])))],
                  columns=["#", "Value", "Detail"], rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "uuid-and-token-generator",
    "name": "UUID and Token Generator",
    "tagline": "Generate IDs and secrets",
    "button": "Generate",
    "inputs": [
        Input("kind", "What to make", "select", value=core.KINDS[0], options=core.KINDS),
        Input("count", "How many", value="5", help=f"1 to {core.MAX_COUNT:,} (names and reading use one per line instead)"),
        Input("style", "Write UUIDs as", "select", value=core.STYLES[0], options=core.STYLES),
        Input("length", "Length", value="32",
              help="Tokens: random bytes (8 to 1024; 32 is common). NanoID: characters (8 to 256; 21 is usual)"),
        Input("names", "Names (v3/v5) or IDs to read, one per line", "multiline"),
        Input("namespace", "Namespace for v3/v5", value="DNS", help="DNS, URL, OID, X500 or a UUID of your own"),
        Input("time", "Time for v7 / ULID (empty = now)",
              help="Unix milliseconds, or 2026-12-17 09:30:00Z. A date without +05:00 or Z is read as UTC"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
