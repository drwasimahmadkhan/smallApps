from fractions import Fraction
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

MARKS = """Roll No\tName\tEnglish\tUrdu\tMaths
1\tAli Raza\t80\t45\t30
2\tSara Khan\t90\t60\t85
3\tBilal\t70\tA\t60
4\tHina\t95\t70\t70
5\tOmar\t50\t25\t40
"""


def form(**kw):
    v = {"marks": MARKS, "totals": "100, Urdu 75", "pass_pct": "33", "scale": core.DEFAULT_SCALE,
         "ties": core.TIES[0], "who": core.WHO[0], "view": core.VIEWS[0]}
    v.update(kw)
    return v


def test_result_sheet_worked_by_hand():
    r = core.run(form())
    rows = {row[2]: row for row in r.rows}
    # out of 100 + 75 + 100 = 275. Ali 155 / 275 = 56.3636 -> 56.36, C; Maths 30 < 33 -> Fail
    assert rows["Ali Raza"] == ["3rd", "1", "Ali Raza", "80", "45", "30", "155 / 275", "56.36", "C", "Fail", "Maths"]
    # Sara and Hina both 235 / 275 = 85.45 -> A1, shared 1st; next is 3rd
    assert rows["Sara Khan"][0] == rows["Hina"][0] == "1st"
    assert rows["Sara Khan"][6:10] == ["235 / 275", "85.45", "A1", "Pass"]
    # Bilal absent in Urdu: 130 / 275 = 47.27, D, Fail
    assert rows["Bilal"][4] == "A" and rows["Bilal"][7:] == ["47.27", "D", "Fail", "Urdu"]
    # Omar's Urdu 25 of 75 = 33.33% passes (33% of 75 = 24.75): 115 / 275 = 41.82, D, Pass, 5th
    assert rows["Omar"][0] == "5th" and rows["Omar"][7:10] == ["41.82", "D", "Pass"]
    items = dict(r.items)
    assert items["Passed"] == "3 (60.0%)"
    assert items["Class average"] == "63.27%"  # 870 / 1375
    assert items["Highest"] == "Sara Khan, Hina: 85.45%"
    assert r.columns[3:6] == ["English (100)", "Urdu (75)", "Maths (100)"]


def test_position_rules():
    dense = core.run(form(ties=core.TIES[1]))
    assert [row[0] for row in dense.rows] == ["1st", "1st", "2nd", "3rd", "4th"]
    passed_only = core.run(form(who=core.WHO[1]))
    assert [(row[2], row[0]) for row in passed_only.rows] == [("Sara Khan", "1st"), ("Hina", "1st"), ("Omar", "3rd"),
                                                              ("Ali Raza", "-"), ("Bilal", "-")]
    assert [core.ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 101, 111)] == \
        ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "101st", "111th"]


def test_subject_summary():
    r = core.run(form(view="Subject summary"))
    assert r.rows == [["English", "100", "77", "95", "50", 5, 0, 0],
                      ["Urdu", "75", "50", "70", "25", 4, 0, 1],
                      ["Maths", "100", "57", "85", "30", 4, 1, 0]]


def test_half_marks_commas_and_pass_boundary():
    text = "Name,Science,Art\nZara,24.5,40\nAmna,24.75,40\n"
    r = core.run(form(marks=text, totals="75, Art 50"))
    rows = {row[1]: row for row in r.rows}
    assert rows["Zara"][-2:] == ["Fail", "Science"]   # 24.5 < 24.75
    assert rows["Amna"][-2:] == ["Pass", ""]           # exactly 33% passes
    # 64.75 / 125 = 51.8%
    assert rows["Amna"][5] == "51.80" and core.parse_totals("75, Art 50", ["Science", "Art"])["Art"] == Fraction(50)


def test_bad_input_is_refused_with_a_friendly_message():
    with pytest.raises(InputError, match="Row 3 \\(Sara Khan\\): Urdu marks must be at most 75"):
        core.run(form(marks=MARKS.replace("90\t60\t85", "90\t76\t85")))
    with pytest.raises(InputError, match="no marks for Maths"):
        core.run(form(marks=MARKS.replace("\t30\n", "\t\n")))
    with pytest.raises(InputError, match="valid number for Maths marks"):
        core.run(form(marks=MARKS.replace("\t30\n", "\tthirty\n")))
    with pytest.raises(InputError, match="subject \"Science\" that is not a column"):
        core.run(form(totals="100, Science 50"))
    with pytest.raises(InputError, match="highest to the lowest"):
        core.run(form(scale="A 70, A1 80"))
    with pytest.raises(InputError, match="Paste the marks"):
        core.run(form(marks="  \n "))
    with pytest.raises(InputError, match="Pass percentage must be at most 100"):
        core.run(form(pass_pct="133"))
    with pytest.raises(InputError, match="same name"):
        core.run(form(marks="Name,Maths,maths\nA,1,2\n"))


def test_spec_inputs():
    assert len(app.SPEC["inputs"]) == 7 and app.SPEC["inputs"][0].type == "multiline"
    assert core.run({"marks": app.SPEC["inputs"][0].value}).items[0] == ("Students", "2")
