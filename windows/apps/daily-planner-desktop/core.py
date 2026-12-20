"""Daily Planner core: one list for the day, then a time-blocked plan and a live window that shows what to do now.

    13:00-14:00 Lunch and Zuhr        a fixed block: a time range, then what it is (meetings, prayers, school run)
    Write the sales report 2h         a task: what, then how long (2h, 45m, 1h30m, 1.5 h, 90 min, 1:30)
    ! Call the supplier 15m           ! first: an urgent task, planned before the others
    x Emails 30m                      x first: already done, not planned again

Fixed blocks stay where they are. Tasks are placed in the free time between them, urgent ones first and then
in the order typed, each in the earliest gap where it fits whole, with a short gap after each task. With
"split" ticked, a task that fits in no single gap is split over several gaps (no piece under 15 minutes). A
task that still does not fit is listed under "Did not fit"; nothing is squeezed or silently dropped.

The plan is for one day between its start and end (no night shifts past midnight). The live window runs only
while it is open, chimes when a new block starts, and can re-plan the tasks left from the current time.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from smallapps_win.live import Display, LiveView, Tick, countdown, parse_time_of_day
from smallapps_win.spec import Result, fail, number

MAX_LINES = 80
MIN_PIECE = 15            # minutes: the smallest piece of a split task
MAX_TASK = 12 * 60
FIXED, TASK, FREE = "Fixed", "Task", "Free"
_TIME = r"\d{1,2}(?:[:.]\d{2})?(?:\s*[ap]\.?m\.?)?"
_DUR = r"(\d{1,2}:[0-5]\d|(?:\d{1,3}(?:\.\d+)?\s*(?:hours|hour|hrs|hr|h|minutes|minute|mins|min|m)\s*)+)"


@dataclass(frozen=True)
class Item:
    kind: str           # FIXED or TASK
    name: str
    line: int
    start: int = 0      # fixed blocks: minutes from midnight
    end: int = 0
    minutes: int = 0    # tasks
    urgent: bool = False
    done: bool = False


@dataclass
class Block:
    start: int
    end: int
    kind: str
    name: str

    def row(self) -> list:
        return [hhmm(self.start), hhmm(self.end), self.name, self.kind, self.end - self.start]


def hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def hm(m: int) -> str:
    h, mi = divmod(int(m), 60)
    return " ".join(p for p in ((f"{h} h" if h else ""), (f"{mi} min" if mi or not h else "")) if p)


def duration(text: str, label: str) -> int:
    """'2h', '30m', '1h30m', '1.5 h', '90 min', '1:30' -> whole minutes."""
    t = " ".join(text.lower().split())
    m = re.fullmatch(r"(\d{1,2}):([0-5]\d)", t)
    if m:
        mins = int(m[1]) * 60 + int(m[2])
    else:
        total = 0.0
        for n, unit in re.findall(r"(\d{1,3}(?:\.\d+)?)\s*([a-z]+)", t):
            total += float(n) * (60 if unit.startswith("h") else 1)
        mins = round(total)
    if not 5 <= mins <= MAX_TASK:
        fail(f"{label}: a task takes 5 minutes to 12 hours.")
    return mins


def clock_minutes(text: str, label: str) -> int:
    h, m = parse_time_of_day(text, label)
    return h * 60 + m


def parse_day(text: str) -> list[Item]:
    items = []
    for n, raw in enumerate(str(text or "").splitlines(), 1):
        line = " ".join(raw.split())
        if not line or line.startswith("#"):
            continue
        label = f"Line {n}"
        m = re.match(rf"({_TIME})\s*(?:-|–|to)\s*({_TIME})(?:\s+|$)", line, re.I)
        if m:
            a, b = clock_minutes(m[1], label), clock_minutes(m[2], label)
            if b <= a:
                fail(f"{label}: the end time must be after the start time (a plan is for one day).")
            items.append(Item(FIXED, line[m.end():].strip()[:80] or "Busy", n, start=a, end=b))
            continue
        done = bool(re.match(r"x\s", line, re.I))
        body = line[2:].strip() if done else line
        urgent = body.startswith("!")
        body = body.lstrip("!").strip()
        body = re.sub(r"\s*\|\s*", " ", body)
        m = re.search(rf"\s{_DUR}$", " " + body, re.I)
        if not m or not body[:len(body) - len(m[1])].strip():
            fail(f"{label}: \"{line[:40]}\" needs a time range (13:00-14:00 Lunch) or a task with how long it "
                 "takes at the end (Write report 2h).")
        name = body[:len(body) - len(m[1])].strip()[:80]
        items.append(Item(TASK, name, n, minutes=duration(m[1], label), urgent=urgent, done=done))
    if len(items) > MAX_LINES:
        fail(f"Use at most {MAX_LINES} lines.")
    return items


def free_gaps(fixed: list[Item], start: int, end: int) -> list[list[int]]:
    """The free minutes of [start, end) around the fixed blocks; fixed blocks may not overlap."""
    fixed = sorted(fixed, key=lambda f: (f.start, f.line))
    for a, b in zip(fixed, fixed[1:]):
        if b.start < a.end:
            fail(f"Line {a.line} ({a.name}, {hhmm(a.start)}-{hhmm(a.end)}) and line {b.line} ({b.name}, "
                 f"{hhmm(b.start)}-{hhmm(b.end)}) overlap. Change one of them.")
    gaps, t = [], start
    for f in fixed:
        if f.start > t:
            gaps.append([t, min(f.start, end)])
        t = max(t, f.end)
    if t < end:
        gaps.append([t, end])
    return [g for g in gaps if g[1] > g[0]]


def place(tasks: list[Item], gaps: list[list[int]], gap_after: int, split: bool):
    """Put tasks into the gaps. Returns (blocks, tasks that did not fit)."""
    blocks, left = [], []
    for task in sorted(tasks, key=lambda t: (not t.urgent, t.line)):
        whole = next((g for g in gaps if g[1] - g[0] >= task.minutes), None)
        if whole is not None:
            blocks.append(Block(whole[0], whole[0] + task.minutes, TASK, task.name))
            whole[0] = min(whole[1], whole[0] + task.minutes + gap_after)
            continue
        usable = [g for g in gaps if g[1] - g[0] >= MIN_PIECE]
        if split and task.minutes >= 2 * MIN_PIECE and sum(g[1] - g[0] for g in usable) >= task.minutes:
            need, pieces = task.minutes, []
            for g in usable:
                if need <= 0:
                    break
                take = min(need, g[1] - g[0])
                if 0 < need - take < MIN_PIECE:          # leave a last piece of at least 15 minutes
                    take = need - MIN_PIECE
                if take < MIN_PIECE:
                    continue
                pieces.append((g, take))
                need -= take
            if need == 0:
                for i, (g, take) in enumerate(pieces, 1):
                    blocks.append(Block(g[0], g[0] + take, TASK, f"{task.name} (part {i} of {len(pieces)})"))
                    g[0] = min(g[1], g[0] + take + gap_after)
                continue
        left.append(task)
    return blocks, left


def make_plan(items: list[Item], start: int, end: int, gap_after: int, split: bool, now: int | None = None):
    """(blocks in time order with the free time between them, tasks that did not fit). With `now`, tasks are
    planned from that minute on (fixed blocks keep their times)."""
    if end <= start:
        fail("The end of the day must be after its start (a plan is for one day, up to 23:59).")
    fixed = [i for i in items if i.kind == FIXED]
    for f in fixed:
        if f.start < start or f.end > end:
            fail(f"Line {f.line} ({f.name}, {hhmm(f.start)}-{hhmm(f.end)}) is outside the day "
                 f"({hhmm(start)}-{hhmm(end)}). Change the day's start or end, or the block.")
    gaps = free_gaps(fixed, start, end)
    if now is not None:
        gaps = [[max(a, now), b] for a, b in gaps if b > now]
    tasks = [i for i in items if i.kind == TASK and not i.done]
    blocks, left = place(tasks, gaps, gap_after, split)
    blocks += [Block(f.start, f.end, FIXED, f.name) for f in fixed]
    blocks.sort(key=lambda b: (b.start, b.end))
    out, t = [], start if now is None else max(start, min(now, end))
    for b in blocks:
        if b.end <= t and now is not None and b.kind == FIXED:
            out.append(b)
            continue
        if b.start > t:
            out.append(Block(t, b.start, FREE, "Free"))
        out.append(b)
        t = max(t, b.end)
    if t < end:
        out.append(Block(t, end, FREE, "Free"))
    return out, left


def settings(values: dict) -> tuple[int, int, int, bool]:
    start = clock_minutes(values.get("start") or "", "Start of the day")
    end = clock_minutes(values.get("end") or "", "End of the day")
    gap = int(number(values.get("gap") or "0", "Gap after each task (minutes)", integer=True, minimum=0, maximum=60))
    return start, end, gap, bool(values.get("split", True))


def plan_result(values: dict) -> Result:
    start, end, gap, split = settings(values)
    items = parse_day(values.get("plan", ""))
    if not items:
        fail("Type your day: fixed blocks like 13:00-14:00 Lunch and tasks like Write report 2h.")
    blocks, left = make_plan(items, start, end, gap, split)
    tasks = [b for b in blocks if b.kind == TASK]
    fixed = [b for b in blocks if b.kind == FIXED]
    done = [i for i in items if i.kind == TASK and i.done]
    todo = [i for i in items if i.kind == TASK and not i.done]
    free = sum(b.end - b.start for b in blocks if b.kind == FREE)
    planned = sum(b.end - b.start for b in tasks)
    items_out = [("Tasks planned", f"{len(todo) - len(left)} of {len(todo)} ({hm(planned)})"),
                 ("Fixed blocks", f"{len(fixed)} ({hm(sum(b.end - b.start for b in fixed))})"),
                 ("Free time left", hm(free)),
                 ("Did not fit", ", ".join(f"{t.name} ({hm(t.minutes)})" for t in left) or "none"),
                 ("Day", f"{hhmm(start)} to {hhmm(end)} ({hm(end - start)})")]
    note = ""
    if left:
        short = sum(t.minutes for t in left)
        note = (f"{hm(short)} of tasks did not fit. Move or shorten something, lengthen the day"
                + ("" if split else ", or tick Split long tasks") + ".")
    if done:
        note = (note + " " if note else "") + f"{len(done)} task(s) marked x (done) were left out."
    return Result(items=items_out, columns=["From", "To", "What", "Kind", "Minutes"],
                  rows=[b.row() for b in blocks], note=note)


class PlannerView(LiveView):
    title = "Today"
    buttons = (("plan", "Plan the day"), ("replan", "Re-plan from now"), ("sound", "Chime on/off"))
    tick_ms = 1000
    big_font = 48
    text_box = True
    text_label = "Your day (13:00-14:00 Lunch · Write report 2h · ! urgent task 15m · x done task 30m):"
    state_file = "today.json"

    def __init__(self, text: str, start: int, end: int, gap: int, split: bool):
        self.text = self.draft = text
        self.start, self.end, self.gap, self.split = start, end, gap, split
        self.items = parse_day(text)
        self.since: int | None = None        # re-planned from this minute (None = from the start of the day)
        self.day: date | None = None
        self.version = 0
        self.sound = True
        self.blocks: list[Block] = []
        self.left: list[Item] = []
        self.current: tuple | None = None
        self.msg = ""

    def state(self):
        return {"text": self.text, "since": self.since, "day": self.day.isoformat() if self.day else None,
                "sound": self.sound}

    def restore(self, data, from_form: bool) -> None:
        if from_form:
            return
        self.text = self.draft = ""
        self.items = []
        if isinstance(data, dict) and isinstance(data.get("text"), str):
            try:
                self.items = parse_day(data["text"])
                self.text = self.draft = data["text"]
                self.sound = data.get("sound") is not False
                day = date.fromisoformat(data["day"]) if data.get("day") else None
                since = data.get("since")
                if day and isinstance(since, int) and 0 <= since < 1440:
                    self.day, self.since = day, since
            except (ValueError, TypeError) as e:
                self.msg = f"The saved day could not be used ({e})."
            except Exception as e:  # an InputError from a list edited by hand
                self.msg = f"The saved day could not be used: {e}"
        self.version += 1

    def text_changed(self, text: str, t: Tick) -> None:
        self.draft = text

    def _replan(self, now: datetime | None) -> None:
        self.since = None if now is None else now.hour * 60 + now.minute
        self.blocks, self.left = make_plan(self.items, self.start, self.end, self.gap, self.split, self.since)

    def press(self, button: str, t: Tick) -> str | None:
        if button == "sound":
            self.sound = not self.sound
            return "Chime on." if self.sound else "Chime off."
        if button in ("plan", "replan"):
            items = parse_day(self.draft)
            self.items, self.text = items, self.draft
            self.day = t.local.date()
            self._replan(t.local if button == "replan" else None)
            self.current = None
            if not [i for i in items if i.kind == TASK and not i.done]:
                return "Nothing left to plan: add tasks like Write report 2h." if items else "Type your day first."
            return (f"Planned {'from ' + hhmm(self.since) if self.since is not None else 'the day'}"
                    + (f"; {len(self.left)} task(s) did not fit." if self.left else "."))
        return None

    def render(self, t: Tick) -> Display:
        now = t.local
        if self.day != now.date():            # a new day (or the first tick): plan it from the start
            self.day = now.date()
            try:
                self._replan(None)
            except Exception as e:
                self.blocks, self.left, self.msg = [], [], str(e)
        elif not self.blocks and self.items:
            try:
                self.blocks, self.left = make_plan(self.items, self.start, self.end, self.gap, self.split, self.since)
            except Exception as e:
                self.msg = str(e)
        minute = now.hour * 60 + now.minute + now.second / 60 + now.microsecond / 6e7
        cur = next((b for b in self.blocks if b.start <= minute < b.end and b.kind != FREE), None) or \
            next((b for b in self.blocks if b.start <= minute < b.end), None)
        key = (cur.start, cur.name) if cur else None
        chime = self.sound and self.current is not None and key != self.current and key is not None
        self.current = key
        upcoming = [b for b in self.blocks if b.start > minute and b.kind != FREE][:3]
        lines = [f"{hhmm(b.start)}-{hhmm(b.end)}  {b.name}" for b in upcoming]
        if self.left:
            lines.append("Did not fit: " + ", ".join(f"{i.name} ({hm(i.minutes)})" for i in self.left)[:120])
        if self.msg:
            lines.append(self.msg)
        if not self.items:
            lines.append("Type your day below and press Plan the day.")
        if cur is None:
            first = next((b for b in self.blocks if b.kind != FREE), None)
            if self.blocks and minute < self.blocks[0].start:
                sub = f"The day starts at {hhmm(self.start)}" + (f": first {first.name}" if first else "")
                return Display(big=f"{now:%H:%M}", sub=sub, lines=lines, text=self.text, text_id=self.version)
            return Display(big=f"{now:%H:%M}", sub="The planned day is over" if self.blocks else "No plan yet",
                           lines=lines, text=self.text, text_id=self.version)
        left = (cur.end - minute) * 60
        nxt = upcoming[0].name if upcoming else "the end of the day"
        if cur.kind == FREE:
            sub, tone = f"Free time until {hhmm(cur.end)}, then {nxt}", "done"
        else:
            sub = f"{'Now' if cur.kind == TASK else 'Fixed'}: {cur.name} until {hhmm(cur.end)}"
            tone = "warn" if cur.kind == TASK and left <= 120 else "normal"
        return Display(big=countdown(left), sub=sub, lines=lines, tone=tone, chime=chime, text=self.text,
                       text_id=self.version)


def make_view(values: dict) -> PlannerView:
    return PlannerView(values.get("plan", ""), *settings(values))
