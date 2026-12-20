"""Meeting Timer core: plan an agenda (start and end of each item, and what the meeting costs) and run it
live, item by item, with a warning near the end of each item and a chime when it runs over.

Cost = people x hourly rate x minutes / 60. A monthly salary is turned into an hourly rate over
22 working days of 8 hours (176 hours), which the label says.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from smallapps_win.live import Display, LiveView, Stopwatch, Tick, clock, countdown, crossed, parse_time_of_day
from smallapps_win.spec import Result, fail, number

PER_HOUR, PER_MONTH = "Per hour", "Monthly salary (176 working hours)"
RATE_KINDS = [PER_HOUR, PER_MONTH]
MONTH_HOURS = 176
MAX_ITEMS, MAX_ITEM_MIN, MAX_TOTAL_MIN = 50, 240, 12 * 60


def parse_agenda(text: str) -> list[tuple[str, int]]:
    """Lines like 'Welcome | 5', 'Sales update - 10 min' or 'Q&A 7.5' -> [(name, seconds)]."""
    items = []
    for n, raw in enumerate(str(text or "").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        m = re.fullmatch(r"(.*?)[\s|,:\-–]*?(\d+(?:\.\d+)?)\s*(?:m|min|mins|minutes?)?\.?", line, re.I)
        if not m or not m[1].strip(" |,:-–"):
            fail(f"Agenda line {n}: \"{line}\" needs a name and minutes, like Welcome | 5.")
        name = m[1].strip(" |,:-–")
        mins = number(m[2], f"minutes on agenda line {n}", minimum=0.5, maximum=MAX_ITEM_MIN)
        items.append((name[:80], round(mins * 60)))
    if not items:
        fail("Type the agenda, one item per line, like Welcome | 5.")
    if len(items) > MAX_ITEMS:
        fail(f"Use at most {MAX_ITEMS} agenda items.")
    if sum(s for _, s in items) > MAX_TOTAL_MIN * 60:
        fail("The agenda is longer than 12 hours; split it into separate meetings.")
    return items


def hourly_rate(people, rate, kind: str) -> tuple[int, float]:
    p = int(number(people, "People attending", integer=True, minimum=1, maximum=1000))
    r = number(rate or "0", "Rate per person", minimum=0, maximum=10_000_000)
    if kind not in RATE_KINDS:
        fail("Choose how the rate is given.")
    return p, (r / MONTH_HOURS if kind == PER_MONTH else r)


def rupees(x: float) -> str:
    return f"Rs {x:,.0f}"


def mmss(seconds: int) -> str:
    m, s = divmod(int(seconds), 60)
    return f"{m}:{s:02d}" if s else f"{m}"


def plan(agenda: str, start: str, people, rate, kind: str, day: datetime) -> Result:
    items = parse_agenda(agenda)
    p, hourly = hourly_rate(people, rate, kind)
    h, mi = parse_time_of_day(start, "Start time")
    at = day.replace(hour=h, minute=mi, second=0, microsecond=0)
    rows, t = [], at
    per_sec = p * hourly / 3600
    for i, (name, secs) in enumerate(items, 1):
        end = t + timedelta(seconds=secs)
        rows.append([i, name, mmss(secs), f"{t:%H:%M}", f"{end:%H:%M}", rupees(per_sec * secs)])
        t = end
    total = sum(s for _, s in items)
    over_midnight = " (next day)" if t.date() != at.date() else ""
    items_out = [("Meeting length", clock(total) if total >= 3600 else f"{total // 60} min" + (f" {total % 60} s" if total % 60 else "")),
                 ("Ends at", f"{t:%H:%M}{over_midnight}"),
                 ("Cost of the meeting", rupees(per_sec * total)),
                 ("Cost per minute", rupees(per_sec * 60)),
                 ("People x hourly rate", f"{p} x {rupees(hourly)}")]
    return Result(items=items_out, columns=["#", "Item", "Minutes", "Starts", "Ends", "Cost"], rows=rows,
                  note="Costs count only the attendees' time at the rate given, not rooms or travel.")


class MeetingRun(LiveView):
    """Runs the agenda: time left in the current item, the whole meeting so far and its running cost."""
    title = "Meeting timer"
    buttons = (("start", "Start"), ("pause", "Pause"), ("next", "Next item"), ("reset", "Reset"))
    big_font = 60

    def __init__(self, items: list[tuple[str, int]], people: int, hourly: float):
        self.items, self.people, self.hourly = items, people, hourly
        self.reset()

    def reset(self) -> None:
        self.sw = Stopwatch()
        self.index = 0
        self.item_start = 0.0
        self.actual: list[float] = []
        self.last_left: float | None = None

    @property
    def finished(self) -> bool:
        return self.index >= len(self.items)

    def warn_at(self, secs: int) -> float:
        return min(60.0, secs / 4)

    def press(self, button: str, t: Tick) -> str | None:
        if button == "start" and not self.finished:
            self.sw.start(t.mono)
        elif button == "pause":
            self.sw.pause(t.mono)
        elif button == "reset":
            self.reset()
        elif button == "next" and not self.finished:
            el = self.sw.elapsed(t.mono)
            self.actual.append(el - self.item_start)
            self.item_start = el
            self.index += 1
            self.last_left = None
            if self.finished:
                self.sw.pause(t.mono)
                return "Meeting finished."
        return None

    def cost(self, seconds: float) -> float:
        return self.people * self.hourly * seconds / 3600

    def render(self, t: Tick) -> Display:
        el = self.sw.elapsed(t.mono)
        planned = sum(s for _, s in self.items)
        lines = [f"Meeting: {clock(el)} of {clock(planned)} planned · cost so far {rupees(self.cost(el))}"]
        for i, (name, secs) in enumerate(self.items):
            if i < len(self.actual):
                mark, extra = "done", f"took {clock(self.actual[i])}"
            elif i == self.index:
                mark, extra = "now ", ""
            else:
                mark, extra = "    ", ""
            lines.append(f"{mark} {i + 1:>2}. {name[:34]:<34} {clock(secs):>8}  {extra}")
        disabled = {"start"} if self.sw.running else {"pause"}
        if self.finished:
            over = el - planned
            return Display(big="Done", sub=f"Took {clock(el)} ({'+' if over >= 0 else '-'}{clock(abs(over))} "
                           f"vs. plan) · cost {rupees(self.cost(el))}", lines=lines, tone="done",
                           disabled={"start", "pause", "next"})
        name, secs = self.items[self.index]
        left = secs - (el - self.item_start)
        ring = self.last_left is not None and crossed(self.last_left, left, 0)
        self.last_left = left
        tone = "alert" if left <= 0 else "warn" if left <= self.warn_at(secs) else "normal"
        if not self.sw.running and el == 0:
            sub = f"Ready: {name} ({clock(secs)}). Press Start."
        else:
            sub = f"Item {self.index + 1} of {len(self.items)}: {name}" + ("" if self.sw.running else " (paused)")
        return Display(big=countdown(left), sub=sub, lines=lines, tone=tone, chime=ring, disabled=disabled)


def make_view(values: dict) -> MeetingRun:
    items = parse_agenda(values.get("agenda", ""))
    p, hourly = hourly_rate(values.get("people", ""), values.get("rate", ""), values.get("kind", PER_HOUR))
    return MeetingRun(items, p, hourly)
