"""Break Reminder core: a day plan of work blocks and breaks, and a live window that counts down each
block, chimes and turns green when it is time to stand up and stretch.

Every `every`-th work block is followed by the long break instead of a short one (0 = no long breaks).
The last block is cut at the end of the day. The live window runs only while it is open: there is no tray
icon and it does not start with Windows. The stretch tips are general everyday advice, not medical advice;
the 20-20-20 rule for eyes is the one the American Academy of Ophthalmology describes.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from smallapps_win.live import Display, LiveView, Stopwatch, Tick, countdown, parse_time_of_day
from smallapps_win.spec import Result, fail, number

WORK, SHORT, LONG = "Work", "Short break", "Long break"
TIPS = ("Stand up and walk around for a minute or two.",
        "Roll your shoulders back slowly ten times.",
        "20-20-20: look at something about 6 metres (20 feet) away for 20 seconds.",
        "Drink a glass of water.",
        "Reach both arms above your head and hold for ten seconds.",
        "Turn your head slowly left and right, five times each way.")


def settings(work, brk, every, long_brk) -> tuple[int, int, int, int]:
    w = round(number(work, "Work minutes", minimum=5, maximum=240) * 60)
    b = round(number(brk, "Break minutes", minimum=1, maximum=120) * 60)
    n = int(number(every or "0", "Long break after how many work blocks", integer=True, minimum=0, maximum=20))
    lb = round(number(long_brk or "0", "Long break minutes", minimum=0, maximum=240) * 60)
    if n and not lb:
        fail("Give the long break's minutes, or set 'Long break after' to 0 for none.")
    if n and lb < b:
        fail("The long break should be at least as long as a short break.")
    return w, b, n, lb


def cycle(w: int, b: int, n: int, lb: int) -> list[tuple[str, int]]:
    """One full cycle of blocks: n work blocks with breaks, the last followed by the long break."""
    if not n:
        return [(WORK, w), (SHORT, b)]
    out = []
    for i in range(n):
        out += [(WORK, w), (LONG, lb) if i == n - 1 else (SHORT, b)]
    return out


def phase_at(blocks: list[tuple[str, int]], elapsed: float) -> tuple[int, str, float, int]:
    """(block number from 0, kind, when it started, its length) at `elapsed` seconds into the cycle-repeat."""
    total = sum(s for _, s in blocks)
    rounds, rest = divmod(max(0.0, elapsed), total)
    start = rounds * total
    for i, (kind, secs) in enumerate(blocks):
        if rest < secs:
            return int(rounds) * len(blocks) + i, kind, start, secs
        rest -= secs
        start += secs
    kind, secs = blocks[0]                   # floating point edge: the next cycle's first block
    return int(rounds + 1) * len(blocks), kind, start, secs


def hm(secs: int) -> str:
    h, m = divmod(int(secs) // 60, 60)
    return " ".join(p for p in ((f"{h} h" if h else ""), (f"{m} min" if m or not h else "")) if p)


def day_plan(start: str, end: str, work, brk, every, long_brk, day: datetime) -> Result:
    w, b, n, lb = settings(work, brk, every, long_brk)
    sh, sm = parse_time_of_day(start, "Start of the day")
    eh, em = parse_time_of_day(end, "End of the day")
    t0 = day.replace(hour=sh, minute=sm, second=0, microsecond=0)
    t1 = day.replace(hour=eh, minute=em, second=0, microsecond=0)
    if t1 == t0:
        fail("The start and end of the day must differ.")
    if t1 < t0:
        t1 += timedelta(days=1)            # a night shift ends the next morning
    blocks, rows, t, i = cycle(w, b, n, lb), [], t0, 0
    totals = {WORK: 0, SHORT: 0, LONG: 0}
    counts = {WORK: 0, SHORT: 0, LONG: 0}
    while t < t1:
        kind, secs = blocks[i % len(blocks)]
        end_t = min(t + timedelta(seconds=secs), t1)
        if kind != WORK and end_t == t1:   # no break squeezed in at the very end of the day
            break
        secs = int((end_t - t).total_seconds())
        rows.append([len(rows) + 1, f"{t:%H:%M}", f"{end_t:%H:%M}", kind, f"{secs / 60:g}"])
        totals[kind] += secs
        counts[kind] += 1
        t, i = end_t, i + 1
    items = [("Work blocks", f"{counts[WORK]} ({hm(totals[WORK])} of work)"),
             ("Breaks", f"{counts[SHORT]} short + {counts[LONG]} long = {hm(totals[SHORT] + totals[LONG])}"),
             ("Day", f"{t0:%H:%M} to {t1:%H:%M}" + (" (next day)" if t1.date() != t0.date() else "")),
             ("Last work block ends", next((r[2] for r in reversed(rows) if r[3] == WORK), "-"))]
    note = "The last work block is shorter when the day ends first." if rows and \
        float(rows[-1][4]) * 60 < w and rows[-1][3] == WORK else ""
    return Result(items=items, columns=["#", "From", "To", "What", "Minutes"], rows=rows, note=note)


class BreakView(LiveView):
    title = "Break reminder"
    buttons = (("start", "Start"), ("pause", "Pause"), ("skip", "Skip to next"), ("reset", "Reset"))
    big_font = 64
    on_top = False
    raise_on_chime = True

    def __init__(self, w: int, b: int, n: int, lb: int):
        self.blocks = cycle(w, b, n, lb)
        self.sw = Stopwatch()
        self.last_block: int | None = None

    def press(self, button: str, t: Tick) -> str | None:
        if button == "start":
            self.sw.start(t.mono)
        elif button == "pause":
            self.sw.pause(t.mono)
        elif button == "reset":
            self.sw.reset()
            self.last_block = None
        elif button == "skip":
            el = self.sw.elapsed(t.mono)
            _, kind, start, secs = phase_at(self.blocks, el)
            self.sw.base += start + secs - el       # jump to the start of the next block
            self.last_block = None
            return "Skipped the break." if kind != WORK else "Break started early."
        return None

    def render(self, t: Tick) -> Display:
        el = self.sw.elapsed(t.mono)
        k, kind, start, secs = phase_at(self.blocks, el)
        left = start + secs - el
        changed = self.last_block is not None and k != self.last_block
        self.last_block = k
        breaks = sum(1 for j in range(k) if self.blocks[j % len(self.blocks)][0] != WORK)
        disabled = {"start"} if self.sw.running else {"pause"}
        paused = "" if self.sw.running else (" (paused)" if el else "")
        lines = [f"Breaks taken: {breaks}"]
        if el == 0 and not self.sw.running:
            return Display(big=countdown(secs), sub="Press Start when you start working", lines=lines,
                           disabled=disabled)
        if kind == WORK:
            at = t.local + timedelta(seconds=left)
            lines.append(f"Next break at {at:%H:%M}" + ("" if self.sw.running else " if you carry on now"))
            return Display(big=countdown(left), sub="Working" + paused, lines=lines,
                           tone="warn" if left <= 60 else "normal", chime=changed, disabled=disabled)
        tip = TIPS[breaks % len(TIPS)]
        return Display(big=countdown(left), sub=f"{kind}: time to stand up and stretch" + paused,
                       lines=[tip] + lines, tone="done", chime=changed, disabled=disabled)


def make_view(values: dict) -> BreakView:
    return BreakView(*settings(values.get("work"), values.get("brk"), values.get("every"), values.get("long_brk")))
