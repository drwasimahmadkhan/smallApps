"""Marks Sheet Calculator core: totals, percentages, grades, pass/fail and class positions from marks
pasted straight from Excel (or typed with commas).

Rules, worked exactly (no float rounding):
- each subject has its own total marks; a student passes a subject at the pass percentage of that
  subject's total or more (33% of 75 = 24.75, so 25 passes and 24 fails); A or Abs means absent, which
  counts as 0 and as failed;
- percentage = marks obtained / total marks x 100, rounded half up to 2 decimals; the grade is read
  from that percentage with the grade scale (below the lowest grade = F);
- a student passes overall only when every subject is passed;
- positions go by total marks. Ties share a position: "1, 1, 3" (standard competition ranking) or
  "1, 1, 2" (dense). Positions can be given to every student or to passed students only.
The grade scale and pass percentage are inputs; the defaults are the scale used by Pakistani boards.
"""
from __future__ import annotations

import csv
import io
import re
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from smallapps_win.spec import InputError, Result, fail, number

DEFAULT_SCALE = "A1 80, A 70, B 60, C 50, D 40, E 33"
TIES = ["1, 1, 3 (standard)", "1, 1, 2 (no gap)"]
WHO = ["All students", "Passed students only"]
VIEWS = ["Result sheet", "Subject summary"]
INFO = re.compile(r"\b(roll|sr|s\.?\s?no|serial|reg(istration)?|id|class|section|father|gr)\b", re.IGNORECASE)
NAME = re.compile(r"\b(name|student)\b", re.IGNORECASE)
ABSENT = {"a", "ab", "abs", "absent"}
MAX_STUDENTS, MAX_SUBJECTS, MAX_TOTAL = 2000, 25, 10000


def clean(value) -> str:
    return " ".join(str(value if value is not None else "").split())


def read_rows(value: str) -> list[list[str]]:
    """Rows pasted from Excel (tab between cells) or typed with commas or semicolons."""
    body = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln for ln in body.split("\n") if ln.strip()]
    if not lines:
        fail("Paste the marks: a first row of column names (Name, then one column per subject), "
             "then one row per student.")
    first = lines[0]
    delim = "\t" if "\t" in first else max(",;", key=first.count) if (first.count(",") or first.count(";")) else None
    if delim is None:
        fail("Put the cells of each row in separate columns (paste from Excel, or separate them with commas).")
    rows = [[clean(c) for c in r] for r in csv.reader(io.StringIO("\n".join(lines)), delimiter=delim)]
    return rows


def frac(text: str, label: str, maximum: float) -> Fraction:
    number(text, label, minimum=0, maximum=maximum)
    d = Decimal(clean(text).replace(",", ""))
    if d != d.quantize(Decimal("0.01")):
        fail(f"{label} can have at most 2 decimals.")
    return Fraction(d)


def parse_totals(text: str, subjects: list[str]) -> dict[str, Fraction]:
    """'100' for every subject, or '100, Urdu 75, Islamiat 50' (first number = the rest)."""
    out: dict[str, Fraction] = {}
    default = None
    for part in [p.strip() for p in re.split(r"[,;\n]", text or "") if p.strip()]:
        m = re.fullmatch(r"(.*?)\s*[:=]?\s*(\d+(?:\.\d+)?)", part)
        if not m:
            fail(f"\"{part}\" in Total marks should be a number, or a subject and its number like Urdu 75.")
        value = frac(m[2], f"Total marks {m[1] or ''}".strip(), MAX_TOTAL)
        if value == 0:
            fail("Total marks must be more than 0.")
        if not m[1]:
            default = value
            continue
        match = [s for s in subjects if s.casefold() == m[1].casefold()]
        if not match:
            fail(f"Total marks name a subject \"{m[1]}\" that is not a column. Subjects: {', '.join(subjects)}.")
        out[match[0]] = value
    for s in subjects:
        if s not in out:
            if default is None:
                fail(f"Give the total marks for {s} (or one number for every subject).")
            out[s] = default
    return out


def parse_scale(text: str) -> list[tuple[str, Fraction]]:
    out = []
    for part in [p.strip() for p in re.split(r"[,;\n]", text or "") if p.strip()]:
        m = re.fullmatch(r"(\S{1,4})\s+(\d+(?:\.\d+)?)%?", part)
        if not m:
            fail(f"\"{part}\" in the grade scale should be a grade and its lowest percentage, like A 70.")
        out.append((m[1], frac(m[2], f"Grade {m[1]}", 100)))
    if not out:
        fail("Enter the grade scale, e.g. " + DEFAULT_SCALE)
    lows = [low for _, low in out]
    if lows != sorted(lows, reverse=True) or len(set(lows)) != len(lows):
        fail("List the grades from the highest to the lowest percentage, each with a different percentage.")
    return out


def pct(got: Fraction, out_of: Fraction) -> Decimal:
    """Percentage rounded half up to 2 decimals (56.3636... -> 56.36)."""
    x = got * 100 / out_of
    return (Decimal(x.numerator) / Decimal(x.denominator)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def grade(p: Decimal, scale) -> str:
    return next((g for g, low in scale if p >= Decimal(low.numerator) / Decimal(low.denominator)), "F")


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def show(x: Fraction) -> str:
    return str(x.numerator) if x.denominator == 1 else f"{float(x):.2f}".rstrip("0").rstrip(".")


def columns(header: list[str]) -> tuple[int, list[int], list[int]]:
    """(name column, other info columns, subject columns)."""
    if len(set(h.casefold() for h in header if h)) != len([h for h in header if h]):
        fail("Two columns have the same name. Give every column its own name.")
    if any(not h for h in header):
        fail("Every column needs a name in the first row.")
    name = next((i for i, h in enumerate(header) if NAME.search(h)), None)
    info = [i for i, h in enumerate(header) if i != name and INFO.search(h)]
    if name is None:
        name = next((i for i in range(len(header)) if i not in info), 0)
    subs = [i for i in range(len(header)) if i != name and i not in info]
    if not subs:
        fail("No subject columns found. The first row should be like: Roll No, Name, English, Urdu, Maths.")
    if len(subs) > MAX_SUBJECTS:
        fail(f"At most {MAX_SUBJECTS} subjects.")
    return name, info, subs


def calculate(v: dict) -> dict:
    rows = read_rows(v.get("marks"))
    header = rows[0]
    ni, info, subs = columns(header)
    subjects = [header[i] for i in subs]
    totals = parse_totals(v.get("totals") or "100", subjects)
    pass_pct = frac(clean(v.get("pass_pct") or "33"), "Pass percentage", 100)
    scale = parse_scale(v.get("scale") or DEFAULT_SCALE)
    if v.get("ties", TIES[0]) not in TIES or v.get("who", WHO[0]) not in WHO:
        fail("Choose how positions are given.")
    students = []
    if len(rows) - 1 > MAX_STUDENTS:
        fail(f"At most {MAX_STUDENTS} students at a time.")
    for n, r in enumerate(rows[1:], start=2):
        if len(r) > len(header) and any(r[len(header):]):
            fail(f"Row {n} has more cells than there are column names.")
        r = r + [""] * (len(header) - len(r))
        name = r[ni]
        if not name:
            fail(f"Row {n}: the student's name is missing.")
        marks, failed, absent = {}, [], []
        for i, s in zip(subs, subjects):
            cell = r[i]
            if cell.casefold() in ABSENT:
                marks[s] = None
                absent.append(s)
                continue
            if not cell:
                fail(f"Row {n} ({name}): no marks for {s}. Write A if the student was absent.")
            try:
                m = frac(cell, f"{s} marks", float(totals[s]))
            except InputError as e:  # name the student in the message
                fail(f"Row {n} ({name}): {e}")
            marks[s] = m
            if m * 100 < pass_pct * totals[s]:
                failed.append(s)
        got = sum((m for m in marks.values() if m is not None), Fraction(0))
        out_of = sum(totals.values(), Fraction(0))
        p = pct(got, out_of)
        students.append({"row": n, "name": name, "info": [r[i] for i in info], "marks": marks, "got": got,
                         "out_of": out_of, "pct": p, "grade": grade(p, scale),
                         "result": "Pass" if not failed and not absent else "Fail", "failed": failed + absent,
                         "absent": absent})
    if not students:
        fail("Add at least one student under the column names.")
    rank_pool = [s for s in students if v.get("who", WHO[0]) == WHO[0] or s["result"] == "Pass"]
    order = sorted(rank_pool, key=lambda s: -s["got"])
    pos, dense, prev = 0, 0, None
    for i, s in enumerate(order, start=1):
        if s["got"] != prev:
            pos, dense, prev = i, dense + 1, s["got"]
        s["position"] = pos if v.get("ties", TIES[0]) == TIES[0] else dense
    for s in students:
        s.setdefault("position", None)
    return {"students": students, "subjects": subjects, "totals": totals, "info": [header[i] for i in info],
            "pass_pct": pass_pct}


def run(v: dict) -> Result:
    view = v.get("view") or VIEWS[0]
    if view not in VIEWS:
        fail("Choose what to show.")
    c = calculate(v)
    st, subjects, totals = c["students"], c["subjects"], c["totals"]
    passed = sum(1 for s in st if s["result"] == "Pass")
    class_avg = pct(sum((s["got"] for s in st), Fraction(0)), sum((s["out_of"] for s in st), Fraction(0)))
    top = max(st, key=lambda s: s["got"])
    tops = [s["name"] for s in st if s["got"] == top["got"]]
    items = [("Students", str(len(st))),
             ("Passed", f"{passed} ({(Decimal(passed) * 100 / len(st)).quantize(Decimal('0.1'), ROUND_HALF_UP)}%)"),
             ("Class average", f"{class_avg}%"), ("Highest", f"{', '.join(tops)}: {top['pct']}%"),
             ("Lowest", f"{min(s['pct'] for s in st)}%")]
    out_of = sum(totals.values(), Fraction(0))
    if view == "Subject summary":
        rows = []
        for s in subjects:
            present = [x["marks"][s] for x in st if x["marks"][s] is not None]
            avg = show(sum(present, Fraction(0)) / len(present)) if present else "-"
            rows.append([s, show(totals[s]), avg, show(max(present)) if present else "-",
                         show(min(present)) if present else "-",
                         sum(1 for x in st if x["marks"][s] is not None and s not in x["failed"]),
                         sum(1 for x in st if x["marks"][s] is not None and s in x["failed"]),
                         sum(1 for x in st if x["marks"][s] is None)])
        return Result(items=items, columns=["Subject", "Out of", "Average", "Highest", "Lowest", "Passed", "Failed",
                                            "Absent"], rows=rows,
                      note=f"Averages are of the students present. Pass mark {show(c['pass_pct'])}% of each subject.")
    ordered = sorted(st, key=lambda s: (s["position"] is None, s["position"] or 0, s["row"]))
    rows = []
    for s in ordered:
        marks = ["A" if s["marks"][x] is None else show(s["marks"][x]) for x in subjects]
        rows.append([ordinal(s["position"]) if s["position"] else "-"] + s["info"] + [s["name"]] + marks +
                    [f"{show(s['got'])} / {show(out_of)}", f"{s['pct']}", s["grade"], s["result"],
                     ", ".join(s["failed"])])
    cols = ["Position"] + c["info"] + ["Name"] + [f"{x} ({show(totals[x])})" for x in subjects] + \
        ["Total", "%", "Grade", "Result", "Failed or absent in"]
    return Result(items=items, columns=cols, rows=rows,
                  note=f"Pass mark {show(c['pass_pct'])}% in each subject. Export CSV saves this sheet for Excel.")
