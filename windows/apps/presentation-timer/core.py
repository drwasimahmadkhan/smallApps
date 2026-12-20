"""Presentation Timer core: a per-slide plan for a talk, and a big live timer that turns amber at the first
warning, red at the final warning, chimes at each, and shows which slide you should be on.

Talk time = time slot - questions at the end. Slide k should end at round(k x talk / slides) seconds, so the
slides share the talk time evenly and add up to it exactly.
"""
from __future__ import annotations

from smallapps_win.live import Display, LiveView, Stopwatch, Tick, clock, countdown, crossed
from smallapps_win.spec import Result, fail, number

MAX_MINUTES, MAX_SLIDES = 600, 500


def settings(slot, slides, qa, warn1, warn2) -> tuple[int, int, int, int, int]:
    """(slot s, slides, Q&A s, first warning s, final warning s), all checked."""
    slot_s = round(number(slot, "Time slot (minutes)", minimum=1, maximum=MAX_MINUTES) * 60)
    n = number(slides, "Number of slides", integer=True, minimum=1, maximum=MAX_SLIDES)
    qa_s = round(number(qa or "0", "Questions at the end (minutes)", minimum=0, maximum=MAX_MINUTES) * 60)
    talk = slot_s - qa_s
    if talk < 60:
        fail("Questions take the whole slot: leave at least 1 minute for the talk.")
    w1 = round(number(warn1 or "0", "First warning (minutes left)", minimum=0, maximum=MAX_MINUTES) * 60)
    w2 = round(number(warn2 or "0", "Final warning (minutes left)", minimum=0, maximum=MAX_MINUTES) * 60)
    if w1 >= talk or w2 >= talk:
        fail(f"Warnings must come before the talk ends: use less than {talk / 60:g} minutes left.")
    if w1 and w2 and w2 >= w1:
        fail("The final warning must come after the first, so give it fewer minutes left.")
    return slot_s, n, qa_s, w1, w2


def slide_ends(talk: int, n: int) -> list[int]:
    """Seconds from the start at which each slide should end."""
    return [round(k * talk / n) for k in range(1, n + 1)]


def length(seconds: int) -> str:
    m, s = divmod(int(seconds), 60)
    return (f"{m} min" if m else "") + (" " if m and s else "") + (f"{s} s" if s or not m else "")


def plan(slot, slides, qa, warn1, warn2) -> Result:
    slot_s, n, qa_s, w1, w2 = settings(slot, slides, qa, warn1, warn2)
    talk = slot_s - qa_s
    ends = slide_ends(talk, n)
    rows, start = [], 0
    for k, end in enumerate(ends, 1):
        rows.append([k, clock(start), clock(end), length(end - start)])
        start = end
    items = [("Time per slide", length(round(talk / n)) + (" on average" if talk % n else "")),
             ("Talk time", f"{length(talk)} of a {length(slot_s)} slot"),
             ("Questions", f"from {clock(talk)} for {length(qa_s)}" if qa_s else "none planned"),
             ("First warning", f"at {clock(talk - w1)} ({length(w1)} left)" if w1 else "off"),
             ("Final warning", f"at {clock(talk - w2)} ({length(w2)} left)" if w2 else "off")]
    note = "Times are from the moment you start talking."
    if talk / n < 20:
        note += " Under 20 seconds a slide is very fast; think about fewer slides."
    return Result(items=items, columns=["Slide", "Start by", "Finish by", "Time"], rows=rows, note=note)


class TalkTimer(LiveView):
    title = "Presentation timer"
    big_font = 72

    def __init__(self, slot_s: int, n: int, qa_s: int, w1: int, w2: int):
        self.slot, self.n, self.qa, self.w1, self.w2 = slot_s, n, qa_s, w1, w2
        self.talk = slot_s - qa_s
        self.ends = slide_ends(self.talk, n)
        self.sw = Stopwatch()
        self.last_el: float | None = None

    def press(self, button: str, t: Tick) -> str | None:
        if button == "start":
            self.sw.start(t.mono)
        elif button == "pause":
            self.sw.pause(t.mono)
        elif button == "reset":
            self.sw.reset()
            self.last_el = None
        return None

    def slide_now(self, el: float) -> int:
        for k, end in enumerate(self.ends, 1):
            if el < end:
                return k
        return self.n

    def render(self, t: Tick) -> Display:
        el = self.sw.elapsed(t.mono)
        prev = self.last_el if self.last_el is not None else el
        self.last_el = el
        marks = [m for m in (self.talk - self.w1 if self.w1 else None, self.talk - self.w2 if self.w2 else None,
                             self.talk, self.slot if self.qa else None) if m is not None]
        ring = any(crossed(-prev, -el, -m) for m in marks)   # elapsed went from below a mark to at or past it
        left = self.talk - el
        lines = [f"Elapsed {clock(el)} · talk ends at {clock(self.talk)}"
                 + (f" · questions {length(self.qa)}" if self.qa else "")]
        disabled = {"start"} if self.sw.running else {"pause"}
        paused = "" if self.sw.running or el == 0 else " (paused)"
        if left > 0:
            k = self.slide_now(el)
            lines.append(f"Slide {k} should finish by {clock(self.ends[k - 1])}")
            tone = "alert" if self.w2 and left <= self.w2 else "warn" if self.w1 and left <= self.w1 else "normal"
            sub = ("Ready. Press Start when you begin." if el == 0 and not self.sw.running
                   else f"On slide {k} of {self.n}{paused}")
            return Display(big=countdown(left), sub=sub, lines=lines, tone=tone, chime=ring, disabled=disabled)
        if self.qa and el < self.slot:
            return Display(big=countdown(self.slot - el), sub="Time for questions" + paused, lines=lines,
                           tone="done", chime=ring, disabled=disabled)
        over = el - self.slot
        return Display(big=countdown(-over), sub=("Over the time slot" if self.qa else "Talk time is up") + paused,
                       lines=lines, tone="alert", chime=ring, disabled=disabled)


def make_view(values: dict) -> TalkTimer:
    return TalkTimer(*settings(values.get("slot"), values.get("slides"), values.get("qa"), values.get("warn1"),
                               values.get("warn2")))
