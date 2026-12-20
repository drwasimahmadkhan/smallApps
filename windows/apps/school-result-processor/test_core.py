from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

ENGLISH = "1 | Ali Raza | 80\n2 | Sara Khan | 90\n3 | Bilal | 30\n4 | Hina | 80\n5 | Usman | 50\n6 | Zara | 60"
URDU = "1 | 70\n2 | 85\n3 | 50\n4 | 70\n5 | A\n6 | 60"
MATHS = "1\t60\n2\t70\n3\t40\n4\t60\n5\t25"          # Zara (6) not entered yet


def form(path, **kw):
    v = {"book": str(path), "action": core.RESULT, "exam": "Annual 2026", "class": "8-A", "subject": "",
         "total": "100", "marks": "", "replace": False, "pass_pct": "33", "scale": core.DEFAULT_SCALE}
    v.update(kw)
    return v


def filled(tmp_path):
    p = tmp_path / "marks.csv"
    core.run(form(p, action=core.ENTER, subject="English", marks=ENGLISH))
    core.run(form(p, action=core.ENTER, subject="Urdu", marks=URDU))
    r = core.run(form(p, action=core.ENTER, subject="Maths", total="75", marks=MATHS))
    assert r.note.startswith("5 Maths marks added.")
    return p


def test_class_result_worked_by_hand(tmp_path):
    r = core.run(form(filled(tmp_path)))
    rows = {row[0]: row for row in r.rows}
    # Sara 90 + 85 + 70 = 245 / 275 = 89.09% A1, 1st. Ali and Hina 210 / 275 = 76.36% A, both 2nd.
    assert rows["2"][2:] == ["90", "85", "70", "245 / 275", "89.09", "A1", "Pass", "1st"]
    assert rows["1"][-4:] == ["76.36", "A", "Pass", "2nd"] and rows["4"][-1] == "2nd"
    # Bilal 30 in English is below 33: fails, 4th. Usman absent in Urdu fails; Maths 25 of 75 passes (>= 24.75).
    assert rows["3"][-2:] == ["Fail: English", "4th"]
    assert rows["5"][2:] == ["50", "A", "25", "75 / 275", "27.27", "F", "Fail: Urdu", "5th"]
    assert rows["6"][4] == "missing" and rows["6"][-2:] == ["Incomplete", ""]
    items = dict(r.items)
    assert r.items[0] == ("Annual 2026, class 8-A", "3 of 5 passed")
    assert items["Incomplete (marks missing)"] == "1"
    assert items["First position"] == "Sara Khan (89.09%)"
    # (89.09 + 76.36 + 43.64 + 76.36 + 27.27) / 5 = 62.544
    assert items["Class average"] == "62.54%"


def test_subject_analysis_and_missing(tmp_path):
    p = filled(tmp_path)
    r = core.run(form(p, action=core.SUBJECTS))
    eng, urdu, maths = r.rows
    # English: 390 / 6 = 65; Sara 90 highest, Bilal 30 lowest; 5 of 6 passed.
    assert eng == ["English", "100", 6, 0, 0, "65", "65.00%", "90 Sara Khan", "30 Bilal", "83.33%"]
    assert urdu[4] == 1 and urdu[5] == "67" and urdu[-1] == "83.33%"     # absent Usman counts as failed
    assert maths[:7] == ["Maths", "75", 5, 1, 0, "51", "68.00%"] and maths[-1] == "100.00%"
    miss = core.run(form(p, action=core.MISSING))
    assert miss.rows == [["6", "Zara", "Maths"]]
    # Entering Zara's Maths completes the class: she gets 60 + 60 + 50 = 170 / 275 = 61.82% B.
    r = core.run(form(p, action=core.ENTER, subject="maths", total="75", marks="06 | 50"))
    assert {row[0]: row for row in r.rows}["6"][-4:] == ["61.82", "B", "Pass", "4th"]


def test_replace_marks_only_when_asked(tmp_path):
    p = filled(tmp_path)
    with pytest.raises(InputError, match="already in the book for roll no 3"):
        core.run(form(p, action=core.ENTER, subject="English", marks="3 | 35"))
    r = core.run(form(p, action=core.ENTER, subject="English", marks="3 | 35", replace=True))
    assert "(1 replaced)" in r.note
    assert {row[0]: row for row in r.rows}["3"][-2:] == ["Pass", "4th"]
    assert p.read_text(encoding="utf-8-sig").splitlines()[-1] == "Annual 2026,8-A,3,Bilal,English,35,100"


def test_bad_input_is_refused(tmp_path):
    p = filled(tmp_path)
    with pytest.raises(InputError, match="at most 75"):
        core.run(form(p, action=core.ENTER, subject="Maths", total="75", marks="6 | 80"))
    with pytest.raises(InputError, match="out of 75 in this exam"):
        core.run(form(p, action=core.ENTER, subject="Maths", total="100", marks="6 | 80"))
    with pytest.raises(InputError, match="roll no 7 is new: give the name"):
        core.run(form(p, action=core.ENTER, subject="Science", marks="7 | 55"))
    with pytest.raises(InputError, match="roll no 1 is Ali Raza in this class, not Ahmed"):
        core.run(form(p, action=core.ENTER, subject="Science", marks="1 | Ahmed | 55"))
    with pytest.raises(InputError, match="Line 2: Enter a valid number for Marks"):
        core.run(form(p, action=core.ENTER, subject="Science", marks="1 | 55\n2 | fifty"))
    with pytest.raises(InputError, match="No marks for Annual 2026, class 9-B"):
        core.run(form(p, **{"class": "9-B"}))
    with pytest.raises(InputError, match="highest to the lowest"):
        core.run(form(p, scale="A 70, A1 80"))
    assert len(p.read_text(encoding="utf-8-sig").splitlines()) == 18      # header + 17 marks, nothing added
    assert app.SPEC["name"] == "School Result Processor"
