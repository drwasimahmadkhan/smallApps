from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)


def form(path, **kw):
    v = {"book": str(path), "action": core.DUES, "student": "", "cls": "", "month": "", "amount": "", "receipt": "",
         "date": "", "note": "", "school": ""}
    v.update(kw)
    return v


def register(tmp_path):
    """Oct: Ali (7-B) 3000, Sara (7-B) 3500, Bilal (8-A) 4000. Nov: whole school at their own fee. Dec: class 7-B."""
    p = tmp_path / "fee register.csv"
    for kw in (dict(student="Ali Raza", cls="7-B", amount="3,000"), dict(student="Sara Khan", cls="7-B", amount="3500"),
               dict(student="Bilal", cls="8-A", amount="Rs 4000")):
        core.run(form(p, action=core.CHARGE, month="Oct-2026", date="01-10-2026", **kw), TODAY)
    core.run(form(p, action=core.CHARGE, month="11-2026", date="01-11-2026"), TODAY)
    core.run(form(p, action=core.CHARGE, month="December 2026", cls="7-b", date="01-12-2026"), TODAY)
    return p


def test_receipt_clears_the_oldest_month_first(tmp_path):
    p = register(tmp_path)
    r = core.run(form(p, action=core.RECEIVE, student="ali raza", amount="4000", date="05-12-2026",
                      school="Iqra Public School"), TODAY)
    items = dict(r.items)
    # Ali owes 3 x 3000 = 9000; 4000 pays Oct (3000) and 1000 of Nov -> 5000 left, Nov part and Dec unpaid.
    assert items["Done"] == "Row 10: payment of Rs 4,000 from Ali Raza, receipt 1"
    assert items["Dues before"] == "Rs 9,000 due" and items["Dues now"] == "Rs 5,000 due"
    assert items["Months still unpaid"] == "Nov-2026 (part), Dec-2026"
    lines = r.text.splitlines()
    assert lines[:2] == ["IQRA PUBLIC SCHOOL", "FEE RECEIPT No. 1"]
    assert "In words: Four Thousand Rupees only" in lines
    assert "For: Oct-2026, Nov-2026 (part)" in lines
    # the next receipt gets the next number
    r = core.run(form(p, action=core.RECEIVE, student="Ali Raza", amount="6000", date="16-12-2026"), TODAY)
    assert dict(r.items)["Dues now"] == "Rs 1,000 advance"
    assert "FEE RECEIPT No. 2" in r.text and "For: Nov-2026, Dec-2026, Rs 1,000 in advance" in r.text


def test_dues_list_worked_by_hand(tmp_path):
    p = register(tmp_path)
    core.run(form(p, action=core.RECEIVE, student="Ali Raza", amount="4000", date="05-12-2026"), TODAY)
    core.run(form(p, action=core.CONCEDE, student="Sara Khan", amount="500", date="05-12-2026", note="sibling"), TODAY)
    r = core.run(form(p), TODAY)
    items = dict(r.items)
    # Sara 3 x 3500 - 500 = 10000; Bilal 2 x 4000 = 8000 (8-A not charged for Dec); Ali 9000 - 4000 = 5000.
    assert items["Total dues"] == "Rs 23,000" and items["Students who owe"] == "3 of 3"
    assert items["Collected so far"] == "Rs 4,000"
    assert [row[0] for row in r.rows] == ["Sara Khan", "Bilal", "Ali Raza"]
    assert r.rows[0][4:7] == ["Rs 10,000 due", 3, "Oct-2026 (part), Nov-2026, Dec-2026"]
    only_8a = core.run(form(p, cls="8-A"), TODAY)
    assert [row[0] for row in only_8a.rows] == ["Bilal"] and dict(only_8a.items)["Total dues"] == "Rs 8,000"
    s = core.run(form(p, action=core.STATEMENT, student="SARA KHAN"), TODAY)
    assert [row[6] for row in s.rows] == ["Rs 3,500 due", "Rs 7,000 due", "Rs 10,500 due", "Rs 10,000 due"]


def test_left_students_are_not_charged_and_words(tmp_path):
    p = register(tmp_path)
    # one fee typed for the whole class replaces each student's own fee: Bilal's Dec fee is 4500
    r = core.run(form(p, action=core.CHARGE, month="Dec-2026", cls="8-A", amount="4500"), TODAY)
    assert r.rows == [["Bilal", "8-A", "Rs 4,500"]]
    core.run(form(p, action=core.LEAVE, student="Bilal", date="10-12-2026"), TODAY)
    r = core.run(form(p, action=core.CHARGE, month="Jan-2027", date="16-12-2026"), TODAY)
    assert [row[0] for row in r.rows] == ["Ali Raza", "Sara Khan"]
    assert dict(r.items)["Total charged"] == "Rs 6,500"
    with pytest.raises(InputError, match="Every student of class 8-A is marked as left"):
        core.run(form(p, action=core.CHARGE, month="Jan-2027", cls="8-A"), TODAY)
    s = core.run(form(p, action=core.STATEMENT, student="bilal"), TODAY)
    assert s.items[0] == ("Bilal", "Rs 12,500 due") and ("Left school", "10-Dec-2026") in s.items
    assert core.words(12505050) == "One Lakh Twenty Five Thousand Fifty Rupees and 50 Paisa only"
    assert core.words(1_00_00_000 * 100) == "One Crore Rupees only"
    assert core.words(115 * 100) == "One Hundred Fifteen Rupees only"


def test_bad_input_is_refused_and_nothing_is_written(tmp_path):
    p = register(tmp_path)
    before = p.read_bytes()
    with pytest.raises(InputError, match="already charged to all 2 students"):
        core.run(form(p, action=core.CHARGE, month="Dec-2026", cls="7-B"), TODAY)
    with pytest.raises(InputError, match="too far ahead"):
        core.run(form(p, action=core.CHARGE, month="Mar-2027"), TODAY)
    with pytest.raises(InputError, match="not a month"):
        core.run(form(p, action=core.CHARGE, month="13-2026"), TODAY)
    with pytest.raises(InputError, match="Did you mean Ali Raza"):
        core.run(form(p, action=core.RECEIVE, student="Ali Rza", amount="100"), TODAY)
    with pytest.raises(InputError, match="more than Bilal's dues of Rs 8,000"):
        core.run(form(p, action=core.CONCEDE, student="Bilal", amount="9000"), TODAY)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.RECEIVE, student="Bilal", amount="four thousand"), TODAY)
    with pytest.raises(InputError, match="greater than 0"):
        core.run(form(p, action=core.RECEIVE, student="Bilal", amount="0"), TODAY)
    with pytest.raises(InputError, match="future"):
        core.run(form(p, action=core.RECEIVE, student="Bilal", amount="100", date="17-12-2026"), TODAY)
    with pytest.raises(InputError, match="new student: enter the monthly fee"):
        core.run(form(p, action=core.CHARGE, student="Hina", month="Dec-2026"), TODAY)
    with pytest.raises(InputError, match="no class called"):
        core.run(form(p, cls="9-C"), TODAY)
    assert p.read_bytes() == before
    core.run(form(p, action=core.RECEIVE, student="Bilal", amount="100", receipt="77"), TODAY)
    with pytest.raises(InputError, match="Receipt 77 is already used"):
        core.run(form(p, action=core.RECEIVE, student="Bilal", amount="100", receipt="77"), TODAY)


def test_register_edited_in_excel_is_checked(tmp_path):
    p = tmp_path / "fees.csv"
    head = "Date,Student,Class,Entry,Month,Amount,Receipt,Note\n"
    p.write_text(head + "01-12-2026,Ali,5,Fee charged,Dec-2026,2000,,\n01-12-2026,ali,5,fee,12-2026,2000,,\n",
                 encoding="utf-8")
    with pytest.raises(InputError, match="Row 3 of the register: ali was already charged for Dec-2026 in row 2"):
        core.run(form(p), TODAY)
    p.write_text(head + "01-12-2026,Ali,5,Fee charged,Dec-2026,2000,,\n02-12-2026,Ali,5,refund,,500,,\n",
                 encoding="utf-8")
    with pytest.raises(InputError, match="Row 3 of the book: Entry \"refund\""):
        core.run(form(p), TODAY)
    with pytest.raises(InputError, match="no book at"):
        core.run(form(tmp_path / "none.csv"), TODAY)
    ids = {i.id for i in app.SPEC["inputs"]}
    assert ids == {"book", "action", "student", "cls", "month", "amount", "receipt", "date", "note", "school"}
