"""Class Timetable Generator core: a weekly school timetable in which no teacher, class or room is ever in
two places at once.

Lessons are typed one per line as  Class | Subject | Teacher | Periods a week  with an optional fifth part,
a shared room (Science Lab, Computer Room). A class's ordinary lessons are in its own room, so only the
named rooms are checked for double booking. Teachers can be marked unavailable on whole days or periods.

Rules: one lesson per class per period; one class per teacher per period; one class per shared room per
period; a subject is spread over the week, at most ceil(periods / school days) times a day for a class (5
periods over 5 days = once a day, 7 over 6 days = at most twice a day).

Method: lessons are placed one period at a time, always the lesson with the fewest free choices left first
(teachers with full weeks and shared rooms go early); each goes to the day where that subject has had the
fewest periods, then the day where the class is least busy, then the earliest period. When a lesson has no
free period, the app tries moving one lesson that blocks it; if that is not enough it starts again in a
different order (up to a fixed number of tries, so the same input always gives the same timetable). If a
timetable is still impossible, the lessons that did not fit are listed.
"""
from __future__ import annotations

import math
import random
import re

from smallapps_win.spec import Result, fail, number

WEEKS = {"Monday to Friday": ["Mon", "Tue", "Wed", "Thu", "Fri"],
         "Monday to Saturday": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
         "Sunday to Thursday": ["Sun", "Mon", "Tue", "Wed", "Thu"]}
VIEWS = ["By class", "By teacher", "By room", "List of lessons"]
DAY_NAMES = {"mon": "Mon", "tue": "Tue", "wed": "Wed", "thu": "Thu", "fri": "Fri", "sat": "Sat", "sun": "Sun"}
MAX_LINES = 500
MAX_PERIODS = 12
MAX_NAME = 40
TRIES = 40


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 'es' if word.endswith('s') else 's'}"


def clean(value) -> str:
    return " ".join(str(value if value is not None else "").split())


def name(value: str, label: str, n: int) -> str:
    t = clean(value)
    if not t:
        fail(f"Line {n} has no {label.lower()}.")
    if len(t) > MAX_NAME:
        fail(f"{label} on line {n} is too long (at most {MAX_NAME} characters).")
    return t


def lessons(value, days: int, periods: int) -> list[dict]:
    lines = [ln for ln in str(value or "").splitlines() if ln.strip()]
    if not lines:
        fail("Type the lessons, one per line: Class | Subject | Teacher | Periods a week, e.g. 9A | Maths | Mr Ali | 6.")
    if len(lines) > MAX_LINES:
        fail(f"There are {len(lines)} lesson lines. This app handles up to {MAX_LINES}.")
    canon: dict[tuple[str, str], str] = {}

    def same(kind: str, t: str) -> str:   # 'mr ali' and 'Mr Ali' are one teacher
        return canon.setdefault((kind, t.casefold()), t)

    out, seen = [], {}
    for n, ln in enumerate(lines, 1):
        parts = [p.strip() for p in re.split(r"\s*[|\t]\s*", ln.strip())]
        if len(parts) not in (4, 5):
            fail(f'Line {n} "{clean(ln)}" should be Class | Subject | Teacher | Periods a week (and an optional '
                 "| Room), with | between them.")
        c = same("class", name(parts[0], "Class", n))
        s = name(parts[1], "Subject", n)
        t = same("teacher", name(parts[2], "Teacher", n))
        k = int(number(parts[3], f"Periods a week on line {n}", minimum=1, maximum=days * periods, integer=True))
        room = same("room", name(parts[4], "Room", n)) if len(parts) == 5 and parts[4] else ""
        key = (c.casefold(), s.casefold())
        if key in seen:
            fail(f"{s} for class {c} is listed twice (lines {seen[key]} and {n}). Put all its periods on one line.")
        seen[key] = n
        limit = math.ceil(k / days)
        out.append({"n": n, "class": c, "subject": s, "teacher": t, "room": room, "count": k, "limit": limit})
    return out


def unavailable(value, week: list[str], periods: int, teachers: set[str]) -> set[tuple[str, int, int]]:
    """'Mr Ali | Fri' or 'Mr Ali | Mon 1-3, Tue 8' -> {(teacher key, day index, period index)}."""
    out = set()
    by_key = {t.casefold(): t for t in teachers}
    for n, ln in enumerate([ln for ln in str(value or "").splitlines() if ln.strip()], 1):
        parts = [p.strip() for p in re.split(r"\s*[|\t]\s*", ln.strip())]
        if len(parts) != 2:
            fail(f'Unavailable line {n} "{clean(ln)}" should be Teacher | Days, e.g. Mr Ali | Fri or Mr Ali | Mon 1-3.')
        tk = clean(parts[0]).casefold()
        if tk not in by_key:
            fail(f'Unavailable line {n}: "{clean(parts[0])}" does not teach any lesson above.')
        for item in re.split(r"\s*[,;]\s*", parts[1]):
            if not item:
                continue
            m = re.fullmatch(r"(?i)([a-z]{3})[a-z]*\.?(?:\s+(\d+)(?:\s*-\s*(\d+))?)?", item.strip())
            if not m or m[1].lower() not in DAY_NAMES:
                fail(f'Unavailable line {n}: "{item}" should be a day, optionally with periods, e.g. Fri or Mon 1-3.')
            day = DAY_NAMES[m[1].lower()]
            if day not in week:
                fail(f"Unavailable line {n}: {day} is not a school day in this week.")
            a = int(m[2]) if m[2] else 1
            b = int(m[3]) if m[3] else (a if m[2] else periods)
            if not 1 <= a <= b <= periods:
                fail(f"Unavailable line {n}: periods {a}-{b} are outside 1 to {periods}.")
            for p in range(a - 1, b):
                out.add((tk, week.index(day), p))
    return out


def precheck(ls: list[dict], days: int, periods: int, blocked: set) -> None:
    slots = days * periods
    for kind, label in (("class", "Class"), ("teacher", "Teacher"), ("room", "Room")):
        load: dict[str, int] = {}
        for x in ls:
            if x[kind]:
                load[x[kind]] = load.get(x[kind], 0) + x["count"]
        for who, k in load.items():
            free = slots - (sum(1 for b in blocked if b[0] == who.casefold()) if kind == "teacher" else 0)
            if k > free:
                fail(f"{label} {who} has {k} periods a week but only {free} periods are available "
                     f"({days} days x {periods} periods{' less unavailable ones' if free < slots else ''}).")


class Grid:
    """Who is busy when; each placed lesson is (lesson index, day, period)."""

    def __init__(self, ls, days, periods, blocked):
        self.ls, self.days, self.periods, self.blocked = ls, days, periods, blocked
        self.cls, self.tch, self.room, self.subj_day, self.cls_day = {}, {}, {}, {}, {}
        self.placed: list[tuple[int, int, int]] = []

    def free(self, i: int, d: int, p: int) -> bool:
        x = self.ls[i]
        return ((x["class"], d, p) not in self.cls and (x["teacher"], d, p) not in self.tch
                and (x["teacher"].casefold(), d, p) not in self.blocked
                and (not x["room"] or (x["room"], d, p) not in self.room)
                and self.subj_day.get((i, d), 0) < x["limit"])

    def options(self, i: int) -> list[tuple[int, int]]:
        return [(d, p) for d in range(self.days) for p in range(self.periods) if self.free(i, d, p)]

    def put(self, i: int, d: int, p: int) -> None:
        x = self.ls[i]
        self.cls[(x["class"], d, p)] = i
        self.tch[(x["teacher"], d, p)] = i
        if x["room"]:
            self.room[(x["room"], d, p)] = i
        self.subj_day[(i, d)] = self.subj_day.get((i, d), 0) + 1
        self.cls_day[(x["class"], d)] = self.cls_day.get((x["class"], d), 0) + 1
        self.placed.append((i, d, p))

    def take(self, i: int, d: int, p: int) -> None:
        x = self.ls[i]
        del self.cls[(x["class"], d, p)]
        del self.tch[(x["teacher"], d, p)]
        if x["room"]:
            del self.room[(x["room"], d, p)]
        self.subj_day[(i, d)] -= 1
        self.cls_day[(x["class"], d)] -= 1
        self.placed.remove((i, d, p))


def attempt(ls, days, periods, blocked, rng: random.Random | None):
    g = Grid(ls, days, periods, blocked)
    left = {i: x["count"] for i, x in enumerate(ls)}
    noise = {i: (rng.random() if rng else 0.0) for i in left}
    failed: dict[int, int] = {}
    while left:
        opts = {i: g.options(i) for i in left}
        i = min(left, key=lambda i: (len(opts[i]) - left[i], noise[i], ls[i]["n"]))
        choices = opts[i]
        x = ls[i]
        if not choices:
            if not repair(g, i):
                failed[i] = failed.get(i, 0) + 1
                if rng is not None:
                    return g, failed   # give up early and try another order
            left[i] -= 1
            if not left[i]:
                del left[i]
            continue
        d, p = min(choices, key=lambda dp: (g.subj_day.get((i, dp[0]), 0), g.cls_day.get((x["class"], dp[0]), 0),
                                           dp[1], (rng.random() if rng else 0), dp[0]))
        g.put(i, d, p)
        left[i] -= 1
        if not left[i]:
            del left[i]
    return g, failed


def repair(g: Grid, i: int) -> bool:
    """Place one period of lesson i by moving one lesson that is in the way to another free period."""
    x = g.ls[i]
    for d in range(g.days):
        for p in range(g.periods):
            if (x["teacher"].casefold(), d, p) in g.blocked or g.subj_day.get((i, d), 0) >= x["limit"]:
                continue
            blockers = {b for b in (g.cls.get((x["class"], d, p)), g.tch.get((x["teacher"], d, p)),
                                    g.room.get((x["room"], d, p)) if x["room"] else None) if b is not None}
            if len(blockers) != 1:
                continue
            b = blockers.pop()
            if b == i:
                continue
            g.take(b, d, p)
            if g.free(i, d, p):
                g.put(i, d, p)
                spot = next(((d2, p2) for d2, p2 in g.options(b) if (d2, p2) != (d, p)), None)
                if spot:
                    g.put(b, *spot)
                    return True
                g.take(i, d, p)
            g.put(b, d, p)
    return False


def build(ls, days, periods, blocked):
    first = attempt(ls, days, periods, blocked, None)   # the plain order, carried through to the end
    if not first[1]:
        return first
    for k in range(1, TRIES):
        g, failed = attempt(ls, days, periods, blocked, random.Random(k))
        if not failed:
            return g, {}
    return first   # nothing fits everything: show the plain try, with the complete list of what did not fit


def run(v: dict) -> Result:
    week_name = v.get("week") or "Monday to Friday"
    if week_name not in WEEKS:
        fail("Choose the school week from the list.")
    week = WEEKS[week_name]
    days = len(week)
    periods = int(number(clean(v.get("periods")) or "", "Periods a day", minimum=1, maximum=MAX_PERIODS, integer=True))
    view = v.get("view") or VIEWS[0]
    if view not in VIEWS:
        fail("Choose how to show the timetable.")
    ls = lessons(v.get("lessons"), days, periods)
    teachers = {x["teacher"] for x in ls}
    blocked = unavailable(v.get("unavailable"), week, periods, teachers)
    precheck(ls, days, periods, blocked)
    g, failed = build(ls, days, periods, blocked)
    total = sum(x["count"] for x in ls)
    placed = len(g.placed)
    classes = sorted({x["class"] for x in ls}, key=str.casefold)
    tlist = sorted(teachers, key=str.casefold)
    rooms = sorted({x["room"] for x in ls if x["room"]}, key=str.casefold)
    load = {t: sum(x["count"] for x in ls if x["teacher"] == t) for t in tlist}
    busiest = max(tlist, key=lambda t: (load[t], t))
    items = [("Lessons placed", f"{placed} of {total} periods"),
             ("Clashes", "none: no teacher, class or shared room is in two places at once"),
             ("Week", f"{days} days x {plural(periods, 'period')} = {days * periods} periods per class"),
             ("Classes and teachers", f"{plural(len(classes), 'class')}, {plural(len(tlist), 'teacher')}"
                                      + (f", {len(rooms)} shared room{'s' if len(rooms) != 1 else ''}" if rooms else "")),
             ("Busiest teacher", f"{busiest}: {load[busiest]} periods a week")]
    if failed:
        items.insert(1, ("Did not fit", "; ".join(f"{ls[i]['class']} {ls[i]['subject']} ({ls[i]['teacher']}): "
                                                  f"{k} period{'s' if k != 1 else ''}" for i, k in failed.items())))
    cols_p = [f"P{p + 1}" for p in range(periods)]
    rows: list[list] = []
    if view == VIEWS[0]:
        for c in classes:
            for d in range(days):
                rows.append([c, week[d]] + [next((f"{ls[i]['subject']} ({ls[i]['teacher']})" for i, dd, pp in g.placed
                                                   if dd == d and pp == p and ls[i]["class"] == c), "-")
                                            for p in range(periods)])
        columns = ["Class", "Day"] + cols_p
    elif view == VIEWS[1]:
        for t in tlist:
            for d in range(days):
                rows.append([t, week[d]] + [next((f"{ls[i]['class']} {ls[i]['subject']}" for i, dd, pp in g.placed
                                                   if dd == d and pp == p and ls[i]["teacher"] == t), "-")
                                            for p in range(periods)])
        columns = ["Teacher", "Day"] + cols_p
    elif view == VIEWS[2]:
        if not rooms:
            fail("No lesson names a shared room, so there is no room timetable. Add a room as the fifth part, "
                 "e.g. 9A | Chemistry | Ms Sana | 2 | Science Lab.")
        for r in rooms:
            for d in range(days):
                rows.append([r, week[d]] + [next((f"{ls[i]['class']} {ls[i]['subject']}" for i, dd, pp in g.placed
                                                   if dd == d and pp == p and ls[i]["room"] == r), "-")
                                            for p in range(periods)])
        columns = ["Room", "Day"] + cols_p
    else:
        for i, d, p in sorted(g.placed, key=lambda t: (t[1], t[2], ls[t[0]]["class"].casefold())):
            x = ls[i]
            rows.append([week[d], p + 1, x["class"], x["subject"], x["teacher"], x["room"]])
        columns = ["Day", "Period", "Class", "Subject", "Teacher", "Room"]
    free_lines = []
    for c in classes:
        used = sum(x["count"] for x in ls if x["class"] == c)
        free_lines.append(f"{c}: {used} lessons, {days * periods - used} free periods")
    note = ("Some lessons did not fit: give a teacher fewer periods, free an unavailable period, or add a period a day."
            if failed else "Use Export CSV to open the timetable in Excel for printing.")
    return Result(items=items, text="\n".join(free_lines), columns=columns, rows=rows, note=note)
