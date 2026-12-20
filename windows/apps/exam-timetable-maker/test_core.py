from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2027, 1, 1)
PAPERS = "Maths | 9A, 9B\nEnglish | 9A, 9B\nPhysics | 9A\nBiology | 9B\nUrdu | 9A, 9B"


def make(papers=PAPERS, start="04-01-2027", per_day=core.PER_DAY[0], rest="0", cap="", off="Sunday"):
    return core.run({"papers": papers, "start": start, "per_day": per_day, "rest": rest, "cap": cap, "off": off}, TODAY)


def sheet(r):
    return [(row[0], row[2], row[3]) for row in r.rows]


def test_shortest_sheet_worked_by_hand():
    # Maths, English and Urdu clash with 4 papers each, Physics and Biology with 3 (they share no class).
    # Placed in that order on the first free day: Mon, Tue, Wed, then Physics and Biology together on Thu.
    r = make()
    assert sheet(r) == [("04-Jan-2027", "", "Maths"), ("05-Jan-2027", "", "English"), ("06-Jan-2027", "", "Urdu"),
                        ("07-Jan-2027", "", "Physics"), ("07-Jan-2027", "", "Biology")]
    items = dict(r.items)
    assert items["Date sheet"] == "5 papers on 4 exam days, 04-Jan-2027 to 07-Jan-2027"
    assert items["Most papers for one class"] == "4 (9A, 9B), so at least 4 exam days are needed"
    assert r.text.splitlines()[1] == "9A: Maths 04-Jan-2027, English 05-Jan-2027, Urdu 06-Jan-2027, Physics 07-Jan-2027"


def test_free_days_sundays_and_session_limit():
    # one free day between papers: Mon 4, Wed 6, Fri 8; Sun 10 is off, so Physics and Biology on Mon 11
    r = make(rest="1")
    assert [d for d, _, _ in sheet(r)] == ["04-Jan-2027", "06-Jan-2027", "08-Jan-2027", "11-Jan-2027", "11-Jan-2027"]
    # only one paper per session: Biology moves to Fri 8
    assert sheet(make(cap="1"))[-1] == ("08-Jan-2027", "", "Biology")


def test_two_sessions_and_fixed_dates():
    r = make(per_day=core.PER_DAY[1])
    assert sheet(r) == [("04-Jan-2027", "Morning", "Maths"), ("04-Jan-2027", "Afternoon", "English"),
                        ("05-Jan-2027", "Morning", "Urdu"), ("05-Jan-2027", "Afternoon", "Physics"),
                        ("05-Jan-2027", "Afternoon", "Biology")]
    # Urdu fixed to Fri 8 Jan (a board paper): the others fill Mon to Thu around it
    r = make(papers=PAPERS.replace("Urdu | 9A, 9B", "Urdu | 9A, 9B | 08-01-2027"))
    assert sheet(r)[-1] == ("08-Jan-2027", "", "Urdu") and len({d for d, _, _ in sheet(r)}) == 4


def test_no_class_ever_has_two_papers_at_once_in_a_big_school():
    classes = [f"{g}{s}" for g in (6, 7, 8, 9, 10) for s in "ABCD"]
    subjects = ["Maths", "English", "Urdu", "Science", "Islamiat", "Pak Studies", "Computer"]
    lines = [f"{sub} | {', '.join(c for c in classes if c.startswith(str(g)))}" for g in (6, 7, 8, 9, 10)
             for sub in subjects]
    lines.append("Combined Quiz | 9A, 10A, 8B")
    r = make(papers="\n".join(lines), rest="1")
    seen = {}
    for d, _, sess, paper, cls in r.rows:
        for c in cls.split(", "):
            assert (d, c) not in seen, f"{c} has {seen[(d, c)]} and {paper} on {d}"
            seen[(d, c)] = paper
    assert len(r.rows) == 36


def test_bad_input_is_refused():
    for kw, msg in ((dict(papers=""), "Type the papers"),
                    (dict(papers="Maths 9A"), "Subject \\| Classes"),
                    (dict(papers="Maths | "), "names no class"),
                    (dict(papers="Maths | 9A\nmaths | 9a"), "listed twice"),
                    (dict(papers="Maths | 9A | 10-01-2027"), "day off"),
                    (dict(papers="Maths | 9A | 02-01-2027"), "before the start date"),
                    (dict(papers="Maths | 9A | 05-01-2027\nUrdu | 9A | 05-01-2027"), "cannot go on 05-Jan-2027"),
                    (dict(start="30-02-2027"), "not a date"),
                    (dict(rest="-1"), "at least 0"), (dict(rest="two"), "valid number"),
                    (dict(cap="0"), "at least 1"),
                    (dict(off="Mon, Tue, Wed, Thu, Fri, Sat, Sun"), "Every day")):
        with pytest.raises(InputError, match=msg):
            make(**kw)


def test_spec():
    assert app.SPEC["name"] == "Exam Timetable Maker" and app.SPEC["tagline"] == "Exam schedule without clashes"
