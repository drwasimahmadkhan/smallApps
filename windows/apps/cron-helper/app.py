"""Cron Helper — build and explain cron lines."""
from datetime import datetime

import core
from smallapps_win.spec import Input, Result, fail, number

EXPLAIN, BUILD = "Explain a cron line", "Build a cron line"


def compute(v: dict, now: datetime | None = None) -> Result:
    now = now or datetime.now()
    mode = v.get("mode") or EXPLAIN
    if mode not in (EXPLAIN, BUILD):
        fail("Choose Explain or Build.")
    count = int(number(v.get("count") or "10", "How many next runs", integer=True, minimum=1, maximum=core.MAX_RUNS))
    start = core.parse_start(v.get("start"), now)
    warn = ""
    if mode == BUILD:
        line, warn = core.build(v.get("freq"), v.get("every_n"), v.get("at_time"), v.get("weekdays"),
                                v.get("day_of_month"), v.get("month"))
    else:
        line = v.get("line")
    c = core.Cron(line)
    runs = c.next_runs(start, count)
    items = [("Cron line", c.line if not c.source.startswith("@") or mode == BUILD else f"{c.source.split()[0]}  (= {c.line})"),
             ("Means", core.explain(c))]
    for i, label in enumerate(("Minute", "Hour", "Day of month", "Month", "Day of week")):
        items.append((label, f"{c.fields_text[i]}  →  {core.field_words(c, i)}"))
    if c.command:
        items.append(("Command", c.command))
    notes = []
    if warn:
        notes.append(warn)
    if not c.dom_star and not c.dow_star:
        notes.append("Both day fields are set, so cron runs on a day when EITHER one matches (not both).")
    mins = c.minutes
    if len(mins) > 2 and core._step(mins, 0, 59) and 60 % core._step(mins, 0, 59) and not warn:
        notes.append("The minute step does not divide 60, so the count restarts every hour and the gap over the "
                     "hour is shorter.")
    if c.reboot:
        notes.append("@reboot has no clock times, so there are no next runs to list.")
    elif not runs:
        notes.append(f"This line never runs: no matching day in the {core.SEARCH_YEARS} years after the start "
                     "(for example 30 February).")
    elif len(runs) < count:
        notes.append(f"Only {len(runs)} run(s) in the next {core.SEARCH_YEARS} years.")
    notes.append("Times are the clock of the machine that runs cron; GitHub Actions and most cloud schedulers use UTC "
                 "(Pakistan time is UTC+5, so 09:00 PKT is 0 4 * * *).")
    rows = []
    prev = start
    for t in runs:
        gap = t - prev
        rows.append([t.strftime("%Y-%m-%d"), t.strftime("%a"), t.strftime("%H:%M"),
                     _gap(gap) if rows else "after start: " + _gap(gap)])
        prev = t
    return Result(items=items, columns=["Date", "Day", "Time", "Gap"], rows=rows, note=" ".join(notes))


def _gap(d) -> str:
    mins = int(d.total_seconds() // 60)
    days, rest = divmod(mins, 1440)
    h, m = divmod(rest, 60)
    parts = [f"{days} d" if days else "", f"{h} h" if h else "", f"{m} min" if m else ""]
    return " ".join(p for p in parts if p) or "0 min"


SPEC = {
    "slug": "cron-helper",
    "name": "Cron Helper",
    "tagline": "Build and explain cron lines",
    "button": "Go",
    "inputs": [
        Input("mode", "What to do", "select", value=EXPLAIN, options=[EXPLAIN, BUILD]),
        Input("line", "Cron line (for Explain)", value="*/15 9-17 * * 1-5",
              help="minute hour day-of-month month day-of-week, e.g. 0 2 * * * or @daily. A command after it is fine"),
        Input("freq", "How often (for Build)", "select", value="Daily", options=core.FREQS),
        Input("every_n", "Every N (minutes or hours)", value="15"),
        Input("at_time", "At time", value="09:00", help="24-hour 21:30 or 9:30 pm. For Every N hours: one of the run times; the others are N hours apart"),
        Input("weekdays", "Days of week (Weekly)", value="Mon-Fri", help="Mon, Wed, Fri or Mon-Fri"),
        Input("day_of_month", "Day of month (Monthly, Yearly)", value="1"),
        Input("month", "Month (Yearly)", value="Jan", help="Jan or 1"),
        Input("start", "List runs after", help="2026-12-17 09:00. Empty = now"),
        Input("count", "How many next runs", value="10", help="1 to 100"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
