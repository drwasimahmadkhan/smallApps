from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)


def form(path, **kw):
    v = {"book": str(path), "action": core.MARK, "date": "", "absent": "", "leave": "", "late": "",
         "add_names": "", "remove_names": "", "name": "", "status": core.PRESENT, "note": "", "start": "",
         "end": "", "below": ""}
    v.update(kw)
    return v


def three_days(tmp_path):
    p = tmp_path / "class 5.csv"
    core.run(form(p, date="10-12-2026", add_names="Ali\nSara\nBilal, Hina", absent="bilal", late="Sara"), TODAY)
    core.run(form(p, date="11-12-2026", absent="Bilal", leave="hina"), TODAY)
    core.run(form(p, date="12-12-2026", absent="Bilal, Ali", add_names="Zain"), TODAY)
    return p


def test_marking_days_and_the_report_worked_by_hand(tmp_path):
    p = three_days(tmp_path)
    assert p.read_text(encoding="utf-8-sig").splitlines()[:3] == [
        "Date,Name,Status,Note", "10-Dec-2026,Ali,Present,", "10-Dec-2026,Bilal,Absent,"]
    r = core.run(form(p, action=core.REPORT), TODAY)
    items = dict(r.items)
    # Ali P,P,A = 2/3 = 66.7%; Sara Late,P,P = 3/3; Bilal A,A,A = 0; Hina P,Leave,P = 2/3; Zain 1/1.
    # Attended 2+3+0+2+1 = 8 of 3+3+3+3+1 = 13 days -> 61.538% -> 61.5%
    assert items["Days marked"] == "3 (10-Dec-2026 to 12-Dec-2026)"
    assert items["People"] == "5" and items["Average attendance"] == "61.5%"
    assert r.rows[0] == ["Bilal", 3, 0, 0, 0, 3, "0.0%"]
    assert [row[0] for row in r.rows] == ["Bilal", "Ali", "Hina", "Sara", "Zain"]
    assert r.rows[2] == ["Hina", 3, 2, 0, 1, 0, "66.7%"]
    assert r.rows[3] == ["Sara", 3, 2, 1, 0, 0, "100.0%"]
    below = core.run(form(p, action=core.REPORT, below="70"), TODAY)
    assert [row[0] for row in below.rows] == ["Bilal", "Ali", "Hina"]
    assert dict(below.items)["Below the limit"] == "3"


def test_correction_later_row_counts_and_person_detail(tmp_path):
    p = three_days(tmp_path)
    r = core.run(form(p, action=core.FIX, date="11-12-2026", name="BILAL", status=core.PRESENT), TODAY)
    assert dict(r.items)["Was"] == "Absent" and dict(r.items)["Now"] == "Present"
    r = core.run(form(p, action=core.REPORT, name="bilal"), TODAY)
    # A, P (corrected), A = 1 of 3 = 33.3%; the last marked day was an absence -> 1 day in a row
    assert r.items[0] == ("Bilal", "1 of 3 days (33.3%)")
    assert dict(r.items)["Absent in a row now"] == "1 day(s) up to 12-Dec-2026"
    assert [row[2] for row in r.rows] == ["Absent", "Present", "Absent"]
    day = core.run(form(p, action=core.DAY, date="12-12-2026"), TODAY)
    # 12 Dec: Ali and Bilal absent, Sara, Hina and Zain present -> 3 of 5 = 60.0%
    assert dict(day.items)["Attendance"] == "3 of 5 (60.0%)"
    assert [row[0] for row in day.rows] == ["Ali", "Bilal", "Hina", "Sara", "Zain"]


def test_class_list_carries_on_and_removed_people_stop(tmp_path):
    p = three_days(tmp_path)
    r = core.run(form(p, date="14-12-2026", remove_names="Hina", late="zain"), TODAY)
    assert dict(r.items)["Attendance"] == "4 of 4 (100.0%)"  # Ali, Bilal, Sara present, Zain late
    assert r.rows == [["Zain", core.LATE]]
    with pytest.raises(InputError, match="no person in the class called \"Hina\""):
        core.run(form(p, date="15-12-2026", absent="Hina"), TODAY)
    # a missed day can still be filled in later; it uses the class of the day before it
    r = core.run(form(p, date="13-12-2026"), TODAY)
    assert dict(r.items)["Present"] == "5"


def test_bad_input_is_refused_and_nothing_is_written(tmp_path):
    p = three_days(tmp_path)
    before = p.read_bytes()
    with pytest.raises(InputError, match="already marked"):
        core.run(form(p, date="12-12-2026"), TODAY)
    with pytest.raises(InputError, match="future"):
        core.run(form(p, date="17-12-2026"), TODAY)
    with pytest.raises(InputError, match="Did you mean Bilal"):
        core.run(form(p, date="15-12-2026", absent="Bilaal"), TODAY)
    with pytest.raises(InputError, match="two lists"):
        core.run(form(p, date="15-12-2026", absent="Ali", late="ali"), TODAY)
    with pytest.raises(InputError, match="not a date"):
        core.run(form(p, date="32-12-2026"), TODAY)
    with pytest.raises(InputError, match="already marked Absent"):
        core.run(form(p, action=core.FIX, date="10-12-2026", name="Bilal", status="absent"), TODAY)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.REPORT, below="seventy"), TODAY)
    with pytest.raises(InputError, match="at most 100"):
        core.run(form(p, action=core.REPORT, below="150"), TODAY)
    with pytest.raises(InputError, match="formula"):
        core.run(form(p, date="15-12-2026", add_names="=cmd"), TODAY)
    assert p.read_bytes() == before
    with pytest.raises(InputError, match="nobody in the class"):
        core.run(form(tmp_path / "empty.csv", date="15-12-2026"), TODAY)
    assert not (tmp_path / "empty.csv").exists()


def test_register_edited_in_excel(tmp_path):
    p = tmp_path / "team.csv"
    p.write_text("Date;Name;Status;Note\r\n12/14/2026;Asad;P;\r\n12/14/2026;Noor;late;\r\n12/15/2026;Asad;absent;\r\n"
                 "12/15/2026;Noor;p;\r\n", encoding="utf-8")
    r = core.run(form(p, action=core.REPORT), TODAY)
    assert [row[0] for row in r.rows] == ["Asad", "Noor"] and r.rows[0][-1] == "50.0%"
    p.write_text("Date,Name,Status,Note\n14-12-2026,Asad,holiday,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of the book: Status \"holiday\""):
        core.run(form(p, action=core.REPORT), TODAY)


def test_spec_matches_inputs():
    ids = {i.id for i in app.SPEC["inputs"]}
    assert {"book", "action", "date", "absent", "leave", "late", "add_names", "remove_names", "name", "status",
            "note", "start", "end", "below"} == ids


def test_below_limit_uses_the_shown_percentage_and_notes_stay_text(tmp_path):
    p = three_days(tmp_path)
    # Ali and Hina attended 2 of 3 days = 66.666...%, shown as 66.7%: not "below 66.7", but below 66.8
    r = core.run(form(p, action=core.REPORT, below="66.7"), TODAY)
    assert [row[0] for row in r.rows] == ["Bilal"]
    r = core.run(form(p, action=core.REPORT, below="66.8"), TODAY)
    assert [row[0] for row in r.rows] == ["Bilal", "Ali", "Hina"]
    core.run(form(p, date="14-12-2026", absent="Zain", note="-2 for rain"), TODAY)
    assert p.read_text(encoding="utf-8-sig").splitlines()[-1] == "14-Dec-2026,Zain,Absent,'-2 for rain"
    day = core.run(form(p, action=core.DAY, date="14-12-2026"), TODAY)
    assert {row[2] for row in day.rows} == {"-2 for rain"}       # read back exactly as typed
    with pytest.raises(InputError, match="between 0|at most 100"):
        core.run(form(p, action=core.REPORT, below="101"), TODAY)
