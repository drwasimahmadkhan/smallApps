from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

SMALL = ("9A | Maths | Mr Ali | 6\n9A | English | Ms Hina | 5\n9A | Chemistry | Ms Sana | 4 | Science Lab\n"
         "9B | Maths | mr ali | 6\n9B | English | Ms Hina | 5\n9B | Chemistry | Ms Sana | 4 | Science Lab")


def make(lessons=SMALL, week="Monday to Friday", periods="6", unavailable="", view="List of lessons"):
    return core.run({"lessons": lessons, "week": week, "periods": periods, "unavailable": unavailable, "view": view})


def assert_no_clashes(rows):
    seen = set()
    for day, period, cls, subj, teacher, room in rows:
        for who in (("class", cls), ("teacher", teacher.casefold())) + ((("room", room),) if room else ()):
            assert (day, period, who) not in seen, f"{who} twice on {day} period {period}"
            seen.add((day, period, who))


def test_small_school_rules_hold():
    r = make()
    assert dict(r.items)["Lessons placed"] == "30 of 30 periods"
    assert_no_clashes(r.rows)
    count = {}
    for day, _, cls, subj, teacher, _ in r.rows:
        count[(cls, subj, day)] = count.get((cls, subj, day), 0) + 1
    # English 5 a week over 5 days = exactly once a day; Maths 6 over 5 days = at most ceil(6/5) = 2 a day
    assert all(count.get(("9A", "English", d)) == 1 for d in ("Mon", "Tue", "Wed", "Thu", "Fri"))
    assert max(v for (c, s, d), v in count.items() if s == "Maths") == 2
    assert sum(v for (c, s, d), v in count.items() if c == "9B") == 15
    # "mr ali" and "Mr Ali" are one teacher with 12 periods
    assert dict(r.items)["Busiest teacher"] == "Mr Ali: 12 periods a week"


def test_views_and_unavailable_teachers():
    r = make(unavailable="Mr Ali | Fri\nMs Hina | Mon 1-3", view="By teacher")
    ali = [row for row in r.rows if row[0] == "Mr Ali"]
    assert len(ali) == 5 and ali[4][1] == "Fri" and ali[4][2:] == ["-"] * 6
    hina_mon = next(row for row in r.rows if row[:2] == ["Ms Hina", "Mon"])
    assert hina_mon[2:5] == ["-", "-", "-"]
    room = make(view="By room")
    assert room.columns == ["Room", "Day", "P1", "P2", "P3", "P4", "P5", "P6"]
    assert sum(cell != "-" for row in room.rows for cell in row[2:]) == 8   # 4 + 4 Chemistry periods in the lab
    cls = make(view="By class")
    assert cls.rows[0][:2] == ["9A", "Mon"] and "9A: 15 lessons, 15 free periods" in cls.text


def test_a_full_school_week_fits():
    subs = [("Maths", 6), ("English", 5), ("Urdu", 5), ("Physics", 4), ("Chemistry", 4), ("Biology", 4),
            ("Islamiat", 2), ("Computer", 3), ("PE", 2)]
    lines = []
    for ci, c in enumerate(f"{g}{s}" for g in range(6, 10) for s in "ABC"):
        for sub, k in subs:
            teacher = f"{sub} teacher {ci % 2 + 1}" if sub not in ("Computer", "Islamiat", "PE") else f"{sub} teacher"
            room = {"Chemistry": f" | Lab {ci % 2 + 1}", "Computer": " | Computer Room"}.get(sub, "")
            lines.append(f"{c} | {sub} | {teacher} | {k}{room}")
    # 12 classes x 35 periods in a 6 x 6 week; the computer teacher and room are busy 36 of 36 periods
    r = make("\n".join(lines), week="Monday to Saturday", periods="6")
    assert dict(r.items)["Lessons placed"] == "420 of 420 periods"
    assert_no_clashes(r.rows)


def test_impossible_week_lists_what_did_not_fit():
    # one period a day: Maths (T1, free only Thu and Fri) takes both, English (T2, not Mon) then has Tue and Wed
    # for 3 periods, so 1 English period cannot fit
    r = make("9A | Maths | T1 | 2\n9A | English | T2 | 3", periods="1", unavailable="T1 | Mon, Tue, Wed\nT2 | Mon")
    items = dict(r.items)
    assert items["Lessons placed"] == "4 of 5 periods" and items["Did not fit"] == "9A English (T2): 1 period"


def test_bad_input_is_refused():
    for kw, msg in ((dict(lessons=""), "Type the lessons"),
                    (dict(lessons="9A | Maths | 6"), "Class \\| Subject \\| Teacher"),
                    (dict(lessons="9A | Maths | Mr Ali | six"), "valid number"),
                    (dict(lessons="9A | Maths | Mr Ali | 0"), "at least 1"),
                    (dict(lessons="9A | Maths | Mr Ali | 2\n9A | maths | Mr B | 3"), "listed twice"),
                    (dict(lessons="9A | Maths | Mr Ali | 20\n9A | English | Ms Hina | 20"), "Class 9A has 40 periods"),
                    (dict(lessons="9A | Maths | Mr Ali | 20\n9B | Maths | Mr Ali | 20"), "Teacher Mr Ali has 40"),
                    (dict(unavailable="Mr Khan | Fri"), "does not teach"),
                    (dict(unavailable="Mr Ali | Funday"), "should be a day"),
                    (dict(unavailable="Mr Ali | Sat"), "not a school day"),
                    (dict(unavailable="Mr Ali | Mon 5-9"), "outside 1 to 6"),
                    (dict(lessons="9A | Maths | Mr Ali | 2", view="By room"), "names a shared room"),
                    (dict(periods="13"), "at most 12"), (dict(periods=""), "valid number")):
        with pytest.raises(InputError, match=msg):
            make(**kw)


def test_spec():
    assert app.SPEC["name"] == "Class Timetable Generator" and app.SPEC["tagline"] == "Teachers and rooms timetable"
