from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

# Mon 30-Nov to Fri 4-Dec 2026, then Mon 7-Dec (Sat/Sun are not on the sheet); 2-Dec is a holiday for all
SHEET = """Roll No,Name,Father Name,30-11-2026,01-12-2026,02-12-2026,03-12-2026,04-12-2026,07-12-2026
1,Ali Raza,Raza Khan,P,P,H,P,Lt,P
2,Sara Khan,Imran Khan,P,A,H,A,A,A
3,Bilal Ahmed,Ahmed Ali,L,P,,P,P,A
"""


def sheet(tmp_path, text=SHEET, name="Class 7.csv"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8-sig")
    return p


def V(p, **kw):
    v = {"sheet": str(p), "report": core.SUMMARY, "month": "", "limit": "75", "streak": "3", "student": "",
         "start": "", "end": "", "leave_rule": core.LEAVE_RULES[0]}
    v.update(kw)
    return v


def test_summary_worked_by_hand(tmp_path):
    res = core.run(V(sheet(tmp_path)))
    # 5 school days (2-Dec holiday). Ali: 4 P + 1 Lt = 5/5 = 100%. Sara: 1/5 = 20%.
    # Bilal: L, P, P, P, A -> 3 attended of 5 = 60% (leave counts as not attended)
    assert res.rows == [["1", "Ali Raza", 5, 4, 1, 0, 0, "100.0%"],
                        ["2", "Sara Khan", 5, 1, 0, 0, 4, "20.0%"],
                        ["3", "Bilal Ahmed", 5, 3, 0, 1, 1, "60.0%"]]
    items = dict(res.items)
    assert items["School days"] == "5 (30-11-2026 to 07-12-2026)"
    assert items["Class attendance"] == "60.0%"           # (5 + 1 + 3) / 15
    assert items["Below 75%"] == "2"
    # with leave excused Bilal is 3 of 4 = 75.0%
    excused = core.run(V(sheet(tmp_path), leave_rule=core.LEAVE_RULES[1]))
    assert excused.rows[2][-1] == "75.0%"


def test_below_limit_and_absence_runs(tmp_path):
    p = sheet(tmp_path)
    below = core.run(V(p, report=core.BELOW, limit="75"))
    assert [r[1] for r in below.rows] == ["Sara Khan", "Bilal Ahmed"]      # lowest first
    runs = core.run(V(p, report=core.STREAK, streak="3"))
    # Sara: absent 1-Dec, (holiday), 3, 4 and 7-Dec -> 4 marked days in a row, still absent
    assert runs.rows == [["2", "Sara Khan", 4, "01-12-2026", "07-12-2026", "yes"]]


def test_day_by_day_and_one_student(tmp_path):
    p = sheet(tmp_path)
    daily = core.run(V(p, report=core.DAILY))
    assert daily.rows[0] == ["30-11-2026", "Mon", 2, 0, 1, 0, "66.7%"]      # 2 of 3
    assert [r[0] for r in daily.rows] == ["30-11-2026", "01-12-2026", "03-12-2026", "04-12-2026", "07-12-2026"]
    one = core.run(V(p, report=core.ONE, student="bilal ahmed"))
    assert one.items[0] == ("Bilal Ahmed (roll 3)", "60.0% attendance")
    assert one.rows[0] == ["30-11-2026", "Mon", "Leave"]
    by_roll = core.run(V(p, report=core.ONE, student="2", start="03-12-2026"))
    assert dict(by_roll.items)["Days counted"] == "3"


def test_day_number_headings_with_a_month(tmp_path):
    p = sheet(tmp_path, "Name,1,2,3,Total\nAsma,P,A,P,2\nHina,✓,✓,✗,2\n", "Dec.csv")
    res = core.run(V(p, month="Dec 2026"))
    assert res.rows == [["", "Asma", 3, 2, 0, 0, 1, "66.7%"], ["", "Hina", 3, 2, 0, 0, 1, "66.7%"]]
    assert dict(res.items)["School days"] == "3 (01-12-2026 to 03-12-2026)"


def test_bad_input_is_refused_with_a_message(tmp_path):
    p = sheet(tmp_path)
    with pytest.raises(InputError, match="Type the month"):
        core.run(V(sheet(tmp_path, "Name,1,2\nAsma,P,A\n", "n.csv")))
    with pytest.raises(InputError, match="not a mark"):
        core.run(V(sheet(tmp_path, "Name,01-12-2026\nAsma,present?\n", "bad.csv")))
    with pytest.raises(InputError, match="needs a column headed Name"):
        core.run(V(sheet(tmp_path, "Student list,01-12-2026\nAsma,P\n", "x.csv")))
    with pytest.raises(InputError, match="not a real date"):
        core.run(V(sheet(tmp_path, "Name,1,30\nAsma,P,P\n", "feb.csv"), month="2-2026"))
    with pytest.raises(InputError, match="Excel workbook"):
        core.run(V(tmp_path / "class.xlsx"))
    with pytest.raises(InputError, match="Did you mean Sara Khan"):
        core.run(V(p, report=core.ONE, student="Sarah Khan"))
    with pytest.raises(InputError, match="at most 100"):
        core.run(V(p, limit="120"))
    with pytest.raises(InputError, match="after the To date"):
        core.run(V(p, start="07-12-2026", end="01-12-2026"))
