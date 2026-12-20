"""Study Planner (desktop) core: a day-by-day study and revision plan from subjects, exam dates and the
hours each subject still needs.

Subjects are typed one per line as  Subject | Exam date | Hours needed  (e.g. Physics | 10-03-2027 | 30).
The plan is made in half-hour blocks:

* The N calendar days before each exam (N = revision days) are kept for revising that subject (a day off
  in them stays off).
* An exam day is not used for new study, only for revision of a later exam that falls on it.
* Every other day's hours go, half an hour at a time, to the subject that is most behind: the one whose
  remaining hours take up the largest share of the study time left before its revision days begin. When two
  are equally behind, the earlier exam goes first. This finishes every subject on time whenever that is
  possible at all, and spreads subjects out when there is room.
* A limit on hours of one subject per day mixes subjects; it is broken only when a subject would otherwise
  not be finished in time.

If the hours are not enough, the plan says which subjects fall short and by how many hours.
"""
from __future__ import annotations

import re
from bisect import bisect_left
from datetime import date, timedelta
from fractions import Fraction

from smallapps_win.spec import Result, fail, number

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
FULL_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
               "november", "december"]
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MAX_SUBJECTS = 25
MAX_HOURS = 1000          # per subject
MAX_DAYS = 400            # from the start date to the last exam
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



def hours_text(units: int) -> str:
    """Half-hour units -> '2h', '1.5h', '0.5h'."""
    return f"{units // 2}h" if units % 2 == 0 else f"{units / 2:g}h"


def half_hours(value, label: str, *, minimum: float, maximum: float) -> int:
    h = number(value, label, minimum=minimum, maximum=maximum)
    if h * 2 != int(h * 2):
        fail(f"{label} must be in half hours, e.g. 2 or 2.5.")
    return int(h * 2)


def subjects(value, start: date) -> list[dict]:
    lines = [ln for ln in str(value or "").splitlines() if ln.strip()]
    if not lines:
        fail("Type the subjects, one per line: Subject | Exam date | Hours needed, e.g. Physics | 10-03-2027 | 30.")
    if len(lines) > MAX_SUBJECTS:
        fail(f"There are {len(lines)} subjects. The planner handles up to {MAX_SUBJECTS}.")
    out, seen = [], set()
    for n, ln in enumerate(lines, 1):
        parts = [p.strip() for p in re.split(r"\s*[|\t]\s*", ln.strip())]
        if len(parts) != 3:
            fail(f'Line {n} "{clean(ln)}" should be Subject | Exam date | Hours needed (use | between them).')
        name = clean(parts[0])
        if not name:
            fail(f"Line {n} has no subject name.")
        if len(name) > MAX_NAME:
            fail(f"The subject name on line {n} is too long (at most {MAX_NAME} characters).")
        if name.casefold() in seen:
            fail(f"{name} is listed twice. Put each subject on one line.")
        seen.add(name.casefold())
        exam = parse_date(parts[1], f"Exam date on line {n}")
        if exam <= start:
            fail(f"The {name} exam ({show_date(exam)}) is not after the start date ({show_date(start)}).")
        if (exam - start).days > MAX_DAYS:
            fail(f"The {name} exam is more than {MAX_DAYS} days after the start date. Plan a shorter stretch.")
        units = half_hours(parts[2], f"Hours needed for {name}", minimum=0, maximum=MAX_HOURS)
        out.append({"name": name, "exam": exam, "units": units, "order": n})
    return out


def days_off(value) -> tuple[set[int], set[date]]:
    """'Sunday', 'Fri, Sun', '25-12-2026', 'none' -> (weekday numbers, dates)."""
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
        fail("Every day of the week is a day off, so there is no time to study.")
    return weekdays, dates


def plan(subs: list[dict], start: date, per_day: int, off: tuple[set[int], set[date]], rev_days: int,
         cap: int | None) -> dict:
    """The plan as {date: [(subject, units, kind)]} plus what is left unfinished."""
    last = max(s["exam"] for s in subs)
    exams = {}
    for s in subs:
        exams.setdefault(s["exam"], []).append(s["name"])
    all_days = [start + timedelta(days=i) for i in range((last - start).days)]
    working = [d for d in all_days if d.weekday() not in off[0] and d not in off[1]]
    for s in subs:
        s["rev_from"] = s["exam"] - timedelta(days=rev_days)
        s["left"] = s["units"]
        s["done_on"] = None
    days: dict[date, list] = {}
    # revision first: the last rev_days working days before each exam
    rev_of: dict[date, list[dict]] = {}
    for s in subs:
        for d in working:
            if s["rev_from"] <= d < s["exam"]:
                rev_of.setdefault(d, []).append(s)
    study_days = [d for d in working if d not in rev_of and d not in exams]
    for d in working:
        if d in rev_of:
            group = sorted(rev_of[d], key=lambda s: (s["exam"], s["order"]))
            share, extra = divmod(per_day, len(group))
            days[d] = [(s["name"], share + (1 if i < extra else 0), "Revision") for i, s in enumerate(group)
                       if share + (1 if i < extra else 0)]

    def capacity(s, today_index: int, used_today: int) -> int:
        """Half hours still free for s from today (what is left of it) up to its revision days."""
        return (bisect_left(study_days, s["rev_from"]) - today_index) * per_day - used_today

    def feasible(i: int, used: int) -> bool:
        """Can every subject still be finished before its revision days (earliest deadline first)?"""
        need = 0
        for s in sorted((s for s in subs if s["left"] > 0), key=lambda s: s["rev_from"]):
            need += s["left"]
            if need > capacity(s, i, used):
                return False
        return True

    for i, d in enumerate(study_days):
        got = {}
        used = 0
        while used < per_day:
            live = [s for s in subs if s["left"] > 0 and d < s["rev_from"]]
            if not live:
                break

            def key(s):
                room = capacity(s, i, used)
                return (Fraction(s["left"], room) if room > 0 else Fraction(10 ** 9), -s["exam"].toordinal(),
                        -s["order"])
            ranked = sorted(live, key=key, reverse=True)
            within = [s for s in ranked if cap is None or got.get(s["name"], 0) < cap]
            over = [s for s in ranked if s not in within]
            ok_now = feasible(i, used)
            chosen = None
            for s in within:
                s["left"] -= 1
                if not ok_now or feasible(i, used + 1):
                    chosen = s
                    break
                s["left"] += 1
            if chosen is None and over:
                # every subject under the limit is done for today: use the limit only if a free half hour
                # would leave some subject unfinished
                if not ok_now or not feasible(i, used + 1):
                    chosen = over[0]
                    chosen["left"] -= 1
            if chosen is None and within and not over:
                chosen = min(within, key=lambda s: (s["rev_from"], s["order"]))   # earliest deadline first
                chosen["left"] -= 1
            if chosen is None:
                break
            got[chosen["name"]] = got.get(chosen["name"], 0) + 1
            used += 1
            if chosen["left"] == 0:
                chosen["done_on"] = d
        order = {s["name"]: s["order"] for s in subs}
        days[d] = [(name, u, "Study") for name, u in sorted(got.items(), key=lambda kv: order[kv[0]])]
        if used < per_day:
            days[d].append(("(free)", per_day - used, "Free"))
    for d, names in exams.items():
        days.setdefault(d, [])
        days[d] = days[d] + [(n, 0, "Exam") for n in names]
    return {"days": days, "study_days": study_days, "working": working, "last": last}


def run(v: dict, today: date) -> Result:
    start = parse_date(v.get("start"), "Start date") if clean(v.get("start")) else today
    per_day = half_hours(v.get("hours") or "", "Study hours a day", minimum=0.5, maximum=16)
    rev = int(number(clean(v.get("revision")) or "0", "Revision days before each exam", minimum=0, maximum=14,
                     integer=True))
    cap_text = clean(v.get("cap"))
    cap = half_hours(cap_text, "Most hours of one subject a day", minimum=0.5, maximum=16) if cap_text else None
    off = days_off(v.get("off"))
    subs = subjects(v.get("subjects"), start)
    p = plan(subs, start, per_day, off, rev, cap)
    rows = []
    for d in sorted(p["days"]):
        for name, u, kind in p["days"][d]:
            rows.append([show_date(d), DAYS[d.weekday()][:3].title(), name, hours_text(u) if u else "", kind])
    need = sum(s["units"] for s in subs)
    free = sum(u for d in p["days"] for n, u, k in p["days"][d] if k == "Free")
    short = [s for s in subs if s["left"] > 0]
    items = [("Plan", f"{len(subs)} subject{'s' if len(subs) != 1 else ''}, {show_date(start)} to the last exam on "
                      f"{show_date(p['last'])}"),
             ("Study needed", hours_text(need)),
             ("Study days", f"{len(p['study_days'])} ({hours_text(len(p['study_days']) * per_day)} at "
                            f"{hours_text(per_day)} a day)"),
             ("Revision", f"{rev} day{'s' if rev != 1 else ''} before each exam" if rev else "none planned"),
             ("Spare time", hours_text(free))]
    if short:
        items.insert(1, ("Not enough time", "; ".join(f"{s['name']} short by {hours_text(s['left'])}" for s in short)))
    else:
        items.insert(1, ("On track", "every subject is finished before its revision days"))
    lines = []
    for s in sorted(subs, key=lambda s: (s["exam"], s["order"])):
        if s["left"]:
            status = f"{hours_text(s['units'] - s['left'])} of {hours_text(s['units'])} fit; {hours_text(s['left'])} short"
        elif s["units"] == 0:
            status = "no new study needed"
        else:
            status = f"{hours_text(s['units'])} done by {show_date(s['done_on'])}"
        lines.append(f"{s['name']}: exam {show_date(s['exam'])} ({DAYS[s['exam'].weekday()].title()}); {status}")
    note = ("Days off and exam days are left out of new study. Add hours a day, fewer revision days or an earlier "
            "start to close a shortfall." if short else "Spare time is study time not needed by any subject.")
    return Result(items=items, text="\n".join(lines), columns=["Date", "Day", "Subject", "Hours", "What"], rows=rows,
                  note=note)
