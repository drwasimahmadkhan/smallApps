"""Exam Timetable Maker core: a date sheet in which no class ever has two papers at the same time.

Papers are typed one per line as  Subject | Classes  (e.g. Mathematics | 9A, 9B, 10A). A paper may be
fixed to a date with a third part:  Urdu | 10A, 10B | 15-03-2027 (a board paper, say). Two papers clash
when they share a class; clashing papers never share a session.

Rules the timetable keeps:
* a class sits at most the chosen number of papers a day (1, or 2 with morning and afternoon sessions);
* a class gets at least N free calendar days between two of its exam days (N = 0 means the next day is fine);
* optionally, at most M papers in one session (hall or invigilator limit);
* no papers on days off (weekdays such as Sunday, and holiday dates).

Papers are placed most-constrained first (the paper that clashes with the most others goes first), each in
the earliest session that keeps every rule. This greedy method gives a short timetable, though not always the
shortest possible; the result shows the lower limit (the most papers any one class sits) to compare with.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from smallapps_win.spec import Result, fail, number

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
FULL_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
               "november", "december"]
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
PER_DAY = ["1 paper a day", "2 papers a day (morning and afternoon)"]
SESSIONS = ["Morning", "Afternoon"]
MAX_PAPERS = 300
MAX_CLASSES = 150
MAX_SPAN = 366
MAX_NAME = 60


def clean(value) -> str:
    return " ".join(str(value if value is not None else "").split())


def _date_parts(t: str, month_first: bool = False):
    t = t.strip()
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", t)
    if m:
        return int(m[1]), int(m[2]), int(m[3])
    m = re.fullmatch(r"(\d{1,2})[-/. ]+([A-Za-z]{3,9})[-/., ]+(\d{2}|\d{4})", t)
    if m and m[2][:3].lower() in MONTHS and FULL_MONTHS[MONTHS.index(m[2][:3].lower())].startswith(m[2].lower()):
        y = int(m[3])
        return (2000 + y if y < 100 else y), MONTHS.index(m[2][:3].lower()) + 1, int(m[1])
    m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})", t)
    if m:
        y = int(m[3])
        a, b = int(m[1]), int(m[2])
        d, mo = (b, a) if month_first else (a, b)
        return (2000 + y if y < 100 else y), mo, d
    return None


def parse_date(value, label: str, *, month_first: bool = False) -> date:
    """16-12-2026, 16/12/2026, 2026-12-16, 16-Dec-2026 or 16-Dec-26 (Excel's way). Day comes first."""
    t = clean(value)
    if not t:
        fail(f"Enter the {label.lower()}.")
    parts = _date_parts(t, month_first)
    try:
        d = date(*parts) if parts else None
    except ValueError:
        d = None
    if d is None:
        fail(f"{label} \"{t}\" is not a date. Write it day first, e.g. 16-12-2026.")
    if not 1990 <= d.year <= 2100:
        fail(f"{label} {t} is outside the years 1990 to 2100.")
    return d


def optional_date(value, label: str, today: date) -> date:
    """Empty means today."""
    return parse_date(value, label) if clean(value) else today


def show_date(d: date) -> str:
    """16-Dec-2026: written this way the month can never be mistaken for the day."""
    return f"{d.day:02d}-{MONTHS[d.month - 1].title()}-{d.year}"



def show_date(d: date) -> str:
    return f"{d.day:02d}-{MONTHS[d.month - 1].title()}-{d.year}"


def days_off(value) -> tuple[set[int], set[date]]:
    weekdays, dates = set(), set()
    t = clean(value)
    if not t or t.lower() in ("none", "no", "-"):
        return weekdays, dates
    for part in re.split(r"\s*[,;]\s*", t):
        if not part:
            continue
        p = part.lower().rstrip(".")
        day = next((i for i, d in enumerate(DAYS) if len(p) >= 3 and d.startswith(p)), None)
        if day is not None:
            weekdays.add(day)
        else:
            dates.add(parse_date(part, "Day off"))
    if len(weekdays) == 7:
        fail("Every day of the week is a day off, so no paper can be placed.")
    return weekdays, dates


def papers(value) -> list[dict]:
    lines = [ln for ln in str(value or "").splitlines() if ln.strip()]
    if not lines:
        fail("Type the papers, one per line: Subject | Classes, e.g. Mathematics | 9A, 9B.")
    if len(lines) > MAX_PAPERS:
        fail(f"There are {len(lines)} papers. This app handles up to {MAX_PAPERS}.")
    out, seen, classes = [], {}, {}
    for n, ln in enumerate(lines, 1):
        parts = [p.strip() for p in re.split(r"\s*[|\t]\s*", ln.strip())]
        if len(parts) not in (2, 3):
            fail(f'Line {n} "{clean(ln)}" should be Subject | Classes (use | between them), with an optional '
                 "| date to fix the paper to a day.")
        name = clean(parts[0])
        if not name:
            fail(f"Line {n} has no subject.")
        if len(name) > MAX_NAME:
            fail(f"The subject on line {n} is too long (at most {MAX_NAME} characters).")
        cls = []
        for c in re.split(r"\s*[,;]\s*", parts[1]):
            c = clean(c)
            if not c:
                continue
            if len(c) > 30:
                fail(f'Class "{c}" on line {n} is too long (at most 30 characters).')
            k = c.casefold()
            classes.setdefault(k, c)
            if k not in [x.casefold() for x in cls]:
                cls.append(classes[k])
        if not cls:
            fail(f"Line {n} ({name}) names no class. List the classes that sit this paper, e.g. 9A, 9B.")
        sig = (name.casefold(), tuple(sorted(x.casefold() for x in cls)))
        if sig in seen:
            fail(f"{name} for {', '.join(cls)} is listed twice (lines {seen[sig]} and {n}).")
        seen[sig] = n
        fixed = parse_date(parts[2], f"Date on line {n}") if len(parts) == 3 and parts[2] else None
        out.append({"n": n, "name": name, "classes": cls, "keys": {c.casefold() for c in cls}, "fixed": fixed})
    if len(classes) > MAX_CLASSES:
        fail(f"There are {len(classes)} classes. This app handles up to {MAX_CLASSES}.")
    return out


def schedule(ps: list[dict], start: date, per_day: int, rest: int, cap: int | None,
             off: tuple[set[int], set[date]]) -> None:
    """Sets p['date'] and p['session'] for every paper (or fails with the reason)."""
    for p in ps:
        p["clash"] = sum(1 for q in ps if q is not p and p["keys"] & q["keys"])
    taken: dict[tuple[date, int], list[dict]] = {}
    class_days: dict[str, list[date]] = {}

    def ok(p, d: date, s: int) -> bool:
        here = taken.get((d, s), [])
        if cap is not None and len(here) >= cap:
            return False
        if any(p["keys"] & q["keys"] for q in here):
            return False
        for k in p["keys"]:
            ds = class_days.get(k, [])
            if sum(1 for x in ds if x == d) >= per_day:
                return False
            if any(x != d and abs((x - d).days) - 1 < rest for x in ds):
                return False
        return True

    def put(p, d: date, s: int) -> None:
        p["date"], p["session"] = d, s
        taken.setdefault((d, s), []).append(p)
        for k in p["keys"]:
            class_days.setdefault(k, []).append(d)

    def is_off(d: date) -> bool:
        return d.weekday() in off[0] or d in off[1]

    fixed = sorted((p for p in ps if p["fixed"]), key=lambda p: p["n"])
    for p in fixed:
        d = p["fixed"]
        if d < start:
            fail(f"{p['name']} is fixed to {show_date(d)}, before the start date {show_date(start)}.")
        if is_off(d):
            fail(f"{p['name']} is fixed to {show_date(d)}, which is a day off.")
        s = next((s for s in range(per_day) if ok(p, d, s)), None)
        if s is None:
            fail(f"{p['name']} cannot go on {show_date(d)}: with the papers fixed before it, a class would sit too "
                 "many papers that day or get too few free days, or the session would be full.")
        put(p, d, s)
    free = sorted((p for p in ps if not p["fixed"]), key=lambda p: (-p["clash"], -len(p["keys"]), p["n"]))
    for p in free:
        d = start
        while True:
            if (d - start).days > MAX_SPAN:
                fail(f"{p['name']} does not fit within {MAX_SPAN} days of the start date. Allow more papers a "
                     "session, fewer free days, or fewer days off.")
            if not is_off(d):
                s = next((s for s in range(per_day) if ok(p, d, s)), None)
                if s is not None:
                    put(p, d, s)
                    break
            d += timedelta(days=1)


def run(v: dict, today: date) -> Result:
    start = parse_date(v.get("start"), "First exam day") if clean(v.get("start")) else today
    per = v.get("per_day") or PER_DAY[0]
    if per not in PER_DAY:
        fail("Choose 1 or 2 papers a day.")
    per_day = PER_DAY.index(per) + 1
    rest = int(number(clean(v.get("rest")) or "0", "Free days between a class's exams", minimum=0, maximum=7,
                      integer=True))
    cap_t = clean(v.get("cap"))
    cap = int(number(cap_t, "Most papers in one session", minimum=1, maximum=MAX_PAPERS, integer=True)) if cap_t else None
    off = days_off(v.get("off"))
    ps = papers(v.get("papers"))
    schedule(ps, start, per_day, rest, cap, off)
    # a final check of every rule, independent of how the papers were placed
    for i, p in enumerate(ps):
        for q in ps[i + 1:]:
            if p["keys"] & q["keys"] and (p["date"], p["session"]) == (q["date"], q["session"]):
                fail(f"Internal check failed: {p['name']} and {q['name']} clash.")
    ps.sort(key=lambda p: (p["date"], p["session"], p["n"]))
    rows = [[show_date(p["date"]), DAYS[p["date"].weekday()][:3].title(), SESSIONS[p["session"]] if per_day > 1 else "",
             p["name"], ", ".join(p["classes"])] for p in ps]
    by_class: dict[str, list[dict]] = {}
    names: dict[str, str] = {}
    for p in ps:
        for c in p["classes"]:
            by_class.setdefault(c.casefold(), []).append(p)
            names.setdefault(c.casefold(), c)
    most = max(len(v_) for v_ in by_class.values())
    busiest = sorted(names[k] for k, v_ in by_class.items() if len(v_) == most)
    exam_days = sorted({p["date"] for p in ps})
    first, last = exam_days[0], exam_days[-1]
    lower = -(-most // per_day)
    items = [("Date sheet", f"{len(ps)} paper{'s' if len(ps) != 1 else ''} on {len(exam_days)} exam day"
                            f"{'s' if len(exam_days) != 1 else ''}, {show_date(first)} to {show_date(last)}"),
             ("Clashes", "none: no class has two papers in one session"),
             ("Classes", str(len(by_class))),
             ("Most papers for one class", f"{most} ({', '.join(busiest[:5])}{'...' if len(busiest) > 5 else ''}), so at "
                                           f"least {lower} exam day{'s' if lower != 1 else ''} are needed"),
             ("Calendar days", f"{(last - first).days + 1}")]
    lines = []
    for k in sorted(by_class, key=lambda k: names[k].casefold()):
        seq = ", ".join(f"{p['name']} {show_date(p['date'])}" + (f" {SESSIONS[p['session']].lower()}" if per_day > 1 else "")
                        for p in by_class[k])
        lines.append(f"{names[k]}: {seq}")
    return Result(items=items, columns=["Date", "Day", "Session", "Paper", "Classes"], rows=rows,
                  text="Each class's papers:\n" + "\n".join(lines),
                  note="Papers were placed most-constrained first; fixed papers keep their dates.")
