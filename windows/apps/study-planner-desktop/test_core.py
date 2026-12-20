from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2027, 1, 1)


def make(subjects, start="04-01-2027", hours="2", revision="1", off="none", cap=""):
    return core.run({"subjects": subjects, "start": start, "hours": hours, "revision": revision, "off": off,
                     "cap": cap}, TODAY)


def test_small_plan_worked_by_hand():
    # Maths exam Fri 8 Jan needs 4h, English exam Mon 11 Jan needs 3h, 2h a day from Mon 4 Jan, 1 revision day.
    # Revision: Thu 7 Maths, Sun 10 English; Fri 8 is an exam day. Study days: 4, 5, 6 (Maths and English), 9.
    # Half-hour shares go to the subject furthest behind: Mon all Maths (8/12 > 6/16), Tue and Wed one hour each
    # (ties go to the earlier exam), English's last hour on Sat, leaving 1h spare.
    r = make("Maths | 08-01-2027 | 4\nEnglish | 11-01-2027 | 3")
    by_day = {}
    for d, _, subj, h, what in r.rows:
        by_day.setdefault(d, []).append((subj, h, what))
    assert by_day["04-Jan-2027"] == [("Maths", "2h", "Study")]
    assert by_day["05-Jan-2027"] == [("Maths", "1h", "Study"), ("English", "1h", "Study")]
    assert by_day["07-Jan-2027"] == [("Maths", "2h", "Revision")]
    assert by_day["08-Jan-2027"] == [("Maths", "", "Exam")]
    assert by_day["09-Jan-2027"] == [("English", "1h", "Study"), ("(free)", "1h", "Free")]
    items = dict(r.items)
    assert items["Study needed"] == "7h" and items["Study days"] == "4 (8h at 2h a day)" and items["Spare time"] == "1h"
    assert r.text.splitlines()[0] == "Maths: exam 08-Jan-2027 (Friday); 4h done by 06-Jan-2027"


def test_shortfall_is_reported_not_hidden():
    # 10h of Maths before Wed 6 Jan with 2h a day and no revision: only Mon and Tue = 4h, so 6h short
    r = make("Maths | 06-01-2027 | 10", revision="0")
    assert dict(r.items)["Not enough time"] == "Maths short by 6h"
    assert "4h of 10h fit; 6h short" in r.text


def test_deadlines_met_whenever_possible_and_days_off_skipped():
    # A (exam Mon 4 Jan) needs 1.5h, B (exam Wed 6 Jan) needs 2.5h, 1h a day from Fri 1 Jan:
    # A has 3 days (1, 2, 3) = 3h, B has 4 days = 4h; 1.5 + 2.5 = 4 fits exactly only if A is not starved
    r = make("A | 04-01-2027 | 1.5\nB | 06-01-2027 | 2.5", start="01-01-2027", hours="1", revision="0")
    assert dict(r.items)["On track"].startswith("every subject")
    # Sundays off: 4-11 Jan without Sun 10 = 7 days x 2h = 14h for 12h needed, so 2h spare
    r = make("Urdu | 12-01-2027 | 12", hours="2", revision="0", off="Sunday")
    days = [row[0] for row in r.rows if row[4] == "Study"]
    assert "10-Jan-2027" not in days and "09-Jan-2027" in days and dict(r.items)["Spare time"] == "2h"


def test_limit_per_subject_mixes_subjects():
    r = make("Maths | 10-01-2027 | 6\nUrdu | 10-02-2027 | 6", hours="3", revision="0", off="Sun", cap="2")
    first = [row for row in r.rows if row[0] == "04-Jan-2027"]
    assert first == [["04-Jan-2027", "Mon", "Maths", "2h", "Study"], ["04-Jan-2027", "Mon", "Urdu", "1h", "Study"]]
    # the limit gives way when it would leave a subject unfinished: 6h in 2 days at 3h a day needs 3h a day
    r = make("Maths | 06-01-2027 | 6", hours="3", revision="0", cap="1")
    assert dict(r.items)["On track"] and [row[3] for row in r.rows if row[4] == "Study"] == ["3h", "3h"]


def test_bad_input_is_refused():
    for kw, msg in ((dict(subjects=""), "Type the subjects"),
                    (dict(subjects="Maths, 08-01-2027, 4"), "Subject \\| Exam date"),
                    (dict(subjects="Maths | 31-02-2027 | 4"), "not a date"),
                    (dict(subjects="Maths | 01-01-2027 | 4"), "not after the start"),
                    (dict(subjects="Maths | 08-01-2027 | -4"), "at least 0"),
                    (dict(subjects="Maths | 08-01-2027 | 1.3"), "half hours"),
                    (dict(subjects="Maths | 08-01-2027 | 4\nmaths | 09-01-2027 | 2"), "listed twice"),
                    (dict(subjects="Maths | 08-03-2028 | 4"), "more than 400 days"),
                    (dict(subjects="Maths | 08-01-2027 | 4", hours="0"), "at least 0.5"),
                    (dict(subjects="Maths | 08-01-2027 | 4", hours="many"), "valid number"),
                    (dict(subjects="Maths | 08-01-2027 | 4", off="Mon,Tue,Wed,Thu,Fri,Sat,Sun"), "Every day"),
                    (dict(subjects="Maths | 08-01-2027 | 4", off="Holiday"), "not a date"),
                    (dict(subjects="Maths | 08-01-2027 | 4", revision="1.5"), "whole number")):
        with pytest.raises(InputError, match=msg):
            make(**kw)


def test_spec():
    assert app.SPEC["name"] == "Study Planner (desktop)" and app.SPEC["tagline"] == "Subjects and revision plan"
