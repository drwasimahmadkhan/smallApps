"""Student Attendance (desktop) core: reports from a class attendance sheet kept the way school registers
are: one row per student, one column per day.

    Roll No, Name,       01-12-2026, 02-12-2026, 03-12-2026, ...
    1,       Ali Raza,   P,          A,          P
    2,       Sara Khan,  P,          L,          Lt

The sheet is a CSV file (Excel: Save As, CSV UTF-8). Day columns may be headed with dates (01-12-2026,
2026-12-01, 1-Dec-2026) or with day numbers 1 to 31, in which case the month is typed in the app. Other
columns (Father's name, Total...) are ignored. The file is only read, never changed.

Marks: P / Present / 1 / ✓ = present; A / Absent / 0 / ✗ = absent; L / Leave = leave; Lt / Late = late
(counts as attended); H / Holiday or an empty cell = not a school day for that student (not counted).

Attendance % = (present + late) / days counted x 100, rounded half up to one decimal. Leave either counts
as a day not attended (most school rules, the default) or is left out of the days counted (excused).
"""
from __future__ import annotations

import csv
import difflib
import io
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from smallapps_win.spec import Result, fail, number

PRESENT, ABSENT, LEAVE, LATE, OFF = "P", "A", "L", "Lt", ""
MARKS = {"p": PRESENT, "present": PRESENT, "1": PRESENT, "✓": PRESENT, "✔": PRESENT, "yes": PRESENT,
         "a": ABSENT, "absent": ABSENT, "0": ABSENT, "✗": ABSENT, "✘": ABSENT, "n": ABSENT, "no": ABSENT,
         "l": LEAVE, "leave": LEAVE, "lv": LEAVE, "el": LEAVE, "sl": LEAVE,
         "lt": LATE, "late": LATE, "h": OFF, "holiday": OFF, "-": OFF, "": OFF}
SUMMARY, BELOW, STREAK, DAILY, ONE = ("Student summary", "Below the attendance limit", "Absent several days in a row",
                                      "Day by day", "One student")
REPORTS = [SUMMARY, BELOW, STREAK, DAILY, ONE]
LEAVE_RULES = ["Leave counts as a day not attended", "Leave is excused (not counted)"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
MAX_FILE = 20 * 1024 * 1024
MAX_STUDENTS = 2000
MAX_DAYS = 400


# ---------- reading the sheet ----------

def parse_date(text: str, month: tuple[int, int] | None = None) -> date | None:
    """A day-column header as a date, or None when the column is not a day."""
    t = text.strip()
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", t)
    parts = (int(m[1]), int(m[2]), int(m[3])) if m else None
    if not parts:
        m = re.fullmatch(r"(\d{1,2})[-/. ]+([A-Za-z]{3,9})[-/., ]+(\d{2}|\d{4})", t)
        if m and m[2][:3].lower() in MONTHS:
            y = int(m[3])
            parts = (y + 2000 if y < 100 else y, MONTHS.index(m[2][:3].lower()) + 1, int(m[1]))
    if not parts:
        m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})", t)
        if m:
            y = int(m[3])
            parts = (y + 2000 if y < 100 else y, int(m[2]), int(m[1]))
    if not parts and month and re.fullmatch(r"\d{1,2}", t):
        parts = (month[1], month[0], int(t))
    if not parts:
        return None
    try:
        return date(*parts)
    except ValueError:
        fail(f"The column heading \"{t}\" is not a real date. Day first, e.g. 01-12-2026.")


def month_text(value) -> tuple[int, int] | None:
    t = str(value or "").strip()
    if not t:
        return None
    m = re.fullmatch(r"(\d{1,2})[-/. ](\d{4})", t) or re.fullmatch(r"([A-Za-z]{3,9})[-/. ]+(\d{4})", t)
    if not m:
        fail(f"\"{t}\" is not a month. Write it like 12-2026 or Dec 2026.")
    mo = int(m[1]) if m[1].isdigit() else (MONTHS.index(m[1][:3].lower()) + 1 if m[1][:3].lower() in MONTHS else 0)
    y = int(m[2])
    if not 1 <= mo <= 12 or not 1990 <= y <= 2100:
        fail(f"\"{t}\" is not a month between 1990 and 2100.")
    return mo, y


def read_sheet(path: Path, month: tuple[int, int] | None):
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path.name} is too large to be an attendance sheet.")
        raw = path.read_bytes()
    except FileNotFoundError:
        fail(f"There is no sheet at {path}.")
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    if raw[:2] == b"PK":
        fail(f"{path.name} is an Excel workbook. In Excel use File, Save As, 'CSV UTF-8', then choose that file.")
    try:
        body = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        body = raw.decode("cp1252", errors="replace")
    first = next((ln for ln in body.splitlines() if ln.strip()), "")
    delim = max(",;\t", key=first.count) if any(d in first for d in ",;\t") else ","
    rows = [r for r in csv.reader(io.StringIO(body), delimiter=delim) if any(c.strip() for c in r)]
    if not rows:
        fail(f"{path.name} is empty.")
    head = [c.strip() for c in rows[0]]
    low = [h.lower() for h in head]
    name_col = next((i for i, h in enumerate(low) if h in ("name", "student", "student name", "naam")), None)
    if name_col is None:
        fail(f"{path.name} needs a column headed Name (and one column per day). The first row is: {', '.join(head[:6])}.")
    roll_col = next((i for i, h in enumerate(low) if h in ("roll no", "roll no.", "roll", "roll number", "sr", "sr no",
                                                            "s.no", "no", "no.", "id")), None)
    days: list[tuple[int, date]] = []
    numeric_heads = 0
    for i, h in enumerate(head):
        if i in (name_col, roll_col):
            continue
        if re.fullmatch(r"\d{1,2}", h):
            numeric_heads += 1
        d = parse_date(h, month)
        if d:
            days.append((i, d))
    if not days:
        if numeric_heads:
            fail("The day columns are headed with day numbers (1, 2, 3...). Type the month, like 12-2026.")
        fail(f"{path.name} has no day columns. Head them with dates (01-12-2026) or day numbers (1, 2, 3...).")
    if len({d for _, d in days}) != len(days):
        dup = next(d for d in (x for _, x in days) if sum(1 for _, y in days if y == d) > 1)
        fail(f"The date {dup:%d-%m-%Y} has two columns. Merge them in Excel first.")
    if len(days) > MAX_DAYS:
        fail(f"The sheet has {len(days)} day columns; use at most {MAX_DAYS} (one school year).")
    students = []
    for n, r in enumerate(rows[1:], 2):
        name = " ".join(r[name_col].split()) if name_col < len(r) else ""
        if not name:
            continue
        marks = {}
        for i, d in days:
            cell = r[i].strip() if i < len(r) else ""
            key = cell.lower()
            if key not in MARKS:
                fail(f"Row {n} ({name}), column {d:%d-%m-%Y}: \"{cell}\" is not a mark. Use P, A, L, Lt or H "
                     "(or leave it empty).")
            if MARKS[key]:
                marks[d] = MARKS[key]
        roll = r[roll_col].strip() if roll_col is not None and roll_col < len(r) else ""
        students.append({"row": n, "roll": roll, "name": name, "marks": marks})
    if not students:
        fail(f"{path.name} has no student names under the heading row.")
    if len(students) > MAX_STUDENTS:
        fail(f"The sheet has more than {MAX_STUDENTS} students.")
    return students, sorted(d for _, d in days)


# ---------- working it out ----------

def pct(part: int, whole: int) -> str:
    if not whole:
        return "-"
    return f"{(Decimal(part) * 100 / Decimal(whole)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)}%"


def tally(marks: dict, days: list[date], excused: bool) -> dict:
    c = {PRESENT: 0, ABSENT: 0, LEAVE: 0, LATE: 0}
    for d in days:
        if d in marks:
            c[marks[d]] += 1
    c["attended"] = c[PRESENT] + c[LATE]
    c["counted"] = c[PRESENT] + c[LATE] + c[ABSENT] + (0 if excused else c[LEAVE])
    return c


def runs(marks: dict, days: list[date]) -> list[tuple[date, date, int]]:
    """Runs of absences on consecutive marked days (days the student was not marked, such as holidays, are
    skipped, so Friday absent + Monday absent is a run of 2)."""
    out, start, prev, n = [], None, None, 0
    for d in days:
        m = marks.get(d)
        if m is None:
            continue
        if m == ABSENT:
            if n == 0:
                start = d
            n, prev = n + 1, d
        else:
            if n:
                out.append((start, prev, n))
            n = 0
    if n:
        out.append((start, prev, n))
    return out


def find_student(students: list[dict], wanted) -> dict:
    t = " ".join(str(wanted or "").split())
    if not t:
        fail("Type the student's name or roll number.")
    hits = [s for s in students if s["roll"] and s["roll"] == t] or \
        [s for s in students if s["name"].casefold() == t.casefold()]
    if len(hits) > 1:
        fail(f"More than one student is called {t}; type the roll number instead.")
    if hits:
        return hits[0]
    close = difflib.get_close_matches(t.casefold(), [s["name"].casefold() for s in students], n=3, cutoff=0.6)
    names = [s["name"] for s in students if s["name"].casefold() in close]
    fail(f"There is no student \"{t}\" on the sheet." + (f" Did you mean {', '.join(names)}?" if names else ""))


def run(v: dict) -> Result:
    t = str(v.get("sheet") or "").strip().strip('"')
    if not t:
        fail("Choose the attendance sheet (.csv).")
    path = Path(t)
    if path.suffix.lower() in (".xlsx", ".xls"):
        fail(f"{path.name} is an Excel workbook. In Excel use File, Save As, 'CSV UTF-8', then choose that file.")
    report = v.get("report")
    if report not in REPORTS:
        fail("Choose a report.")
    excused = v.get("leave_rule") == LEAVE_RULES[1]
    students, days = read_sheet(path, month_text(v.get("month")))
    start = parse_date(str(v.get("start") or "")) if str(v.get("start") or "").strip() else None
    end = parse_date(str(v.get("end") or "")) if str(v.get("end") or "").strip() else None
    for label, val, d in (("From date", v.get("start"), start), ("To date", v.get("end"), end)):
        if str(val or "").strip() and d is None:
            fail(f"{label} \"{str(val).strip()}\" is not a date. Day first, e.g. 01-12-2026.")
    if start and end and start > end:
        fail("The From date is after the To date.")
    days = [d for d in days if (not start or d >= start) and (not end or d <= end)]
    school = [d for d in days if any(d in s["marks"] for s in students)]
    if not school:
        fail("No day in that range has any marks.")
    span = f"{school[0]:%d-%m-%Y} to {school[-1]:%d-%m-%Y}"
    total_att = sum(tally(s["marks"], school, excused)["attended"] for s in students)
    total_cnt = sum(tally(s["marks"], school, excused)["counted"] for s in students)
    head = [("School days", f"{len(school)} ({span})"), ("Students", str(len(students))),
            ("Class attendance", pct(total_att, total_cnt))]
    rule = "Leave is excused (left out of the days counted)." if excused else "Leave counts as a day not attended."

    if report in (SUMMARY, BELOW):
        limit = number(v.get("limit") or 75, "Attendance limit (%)", minimum=0, maximum=100)
        table = []
        for s in students:
            c = tally(s["marks"], school, excused)
            share = Decimal(c["attended"]) * 100 / Decimal(c["counted"]) if c["counted"] else None
            if report == BELOW and (share is None or share >= Decimal(repr(limit))):
                continue
            table.append((share if share is not None else Decimal(101), s["row"],
                          [s["roll"], s["name"], c["counted"], c[PRESENT], c[LATE], c[LEAVE], c[ABSENT],
                           pct(c["attended"], c["counted"])]))
        table.sort(key=lambda x: (x[0], x[1]) if report == BELOW else (0, x[1]))
        below = sum(1 for s in students if (lambda c: c["counted"] and
                                            Decimal(c["attended"]) * 100 / Decimal(c["counted"]) < Decimal(repr(limit)))(
            tally(s["marks"], school, excused)))
        return Result(items=head + [(f"Below {limit:g}%", str(below))],
                      columns=["Roll No", "Name", "Days counted", "Present", "Late", "Leave", "Absent", "Attendance"],
                      rows=[x[2] for x in table],
                      note=("Lowest first. " if report == BELOW else "") + "Attendance = (Present + Late) / days "
                           f"counted. {rule}")
    if report == STREAK:
        need = int(number(v.get("streak") or 3, "Days in a row", integer=True, minimum=2, maximum=60))
        rows = []
        for s in students:
            for a, b, n in runs(s["marks"], school):
                if n >= need:
                    now = b == max((d for d in school if d in s["marks"]), default=None)
                    rows.append([s["roll"], s["name"], n, f"{a:%d-%m-%Y}", f"{b:%d-%m-%Y}", "yes" if now else ""])
        rows.sort(key=lambda r: (-r[2], r[1].casefold()))
        return Result(items=head + [(f"Absent {need}+ marked days in a row", f"{len({r[1] for r in rows})} students")],
                      columns=["Roll No", "Name", "Days in a row", "From", "To", "Still absent"], rows=rows,
                      note="Holidays and unmarked days are skipped, so absent on Friday and Monday is 2 in a row. "
                           "'Still absent' = the run reaches the last day marked for that student.")
    if report == DAILY:
        rows = []
        for d in school:
            c = {k: sum(1 for s in students if s["marks"].get(d) == k) for k in (PRESENT, LATE, LEAVE, ABSENT)}
            cnt = c[PRESENT] + c[LATE] + c[ABSENT] + (0 if excused else c[LEAVE])
            rows.append([f"{d:%d-%m-%Y}", f"{d:%a}", c[PRESENT], c[LATE], c[LEAVE], c[ABSENT],
                         pct(c[PRESENT] + c[LATE], cnt)])
        return Result(items=head, columns=["Date", "Day", "Present", "Late", "Leave", "Absent", "Attendance"],
                      rows=rows, note=rule)
    s = find_student(students, v.get("student"))
    c = tally(s["marks"], school, excused)
    longest = max((n for _, _, n in runs(s["marks"], school)), default=0)
    names = {PRESENT: "Present", ABSENT: "Absent", LEAVE: "Leave", LATE: "Late"}
    return Result(items=[(s["name"] + (f" (roll {s['roll']})" if s["roll"] else ""),
                          f"{pct(c['attended'], c['counted'])} attendance"),
                         ("Days counted", str(c["counted"])), ("Present", str(c[PRESENT])), ("Late", str(c[LATE])),
                         ("Leave", str(c[LEAVE])), ("Absent", str(c[ABSENT])),
                         ("Longest absence in a row", f"{longest} day(s)" if longest else "none")],
                  columns=["Date", "Day", "Mark"],
                  rows=[[f"{d:%d-%m-%Y}", f"{d:%a}", names[s["marks"][d]]] for d in school if d in s["marks"]],
                  note=rule)
