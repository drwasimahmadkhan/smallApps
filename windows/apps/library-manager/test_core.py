from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)


def form(path, **kw):
    v = {"book_file": str(path), "action": core.OUT, "book": "", "borrower": "", "date": "", "loan_days": "14",
         "fine": "5", "max_books": "", "note": ""}
    v.update(kw)
    return v


def library(tmp_path):
    p = tmp_path / "library.csv"
    for kw in (dict(action=core.ISSUE, book="URD-5 #1", borrower="Ayesha Khan", date="20-11-2026"),
               dict(action=core.ISSUE, book="Sci-7", borrower="Bilal", date="25-11-2026"),
               dict(action=core.ISSUE, book="Math 8", borrower="ayesha khan", date="01-12-2026"),
               dict(action=core.RETURN, book="urd-5 #1", date="06-12-2026"),
               dict(action=core.RENEW, book="Sci-7", date="08-12-2026"),
               dict(action=core.ISSUE, book="URD-5 #1", borrower="Hamza", date="10-12-2026")):
        core.run(form(p, **kw), TODAY)
    return p


def test_books_out_worked_by_hand(tmp_path):
    p = library(tmp_path)
    r = core.run(form(p), TODAY)
    items = dict(r.items)
    # Math 8 issued 1 Dec + 14 days = due 15 Dec: 1 day late on 16 Dec at Rs 5 a day = Rs 5.
    # Sci-7 issued 25 Nov (due 9 Dec), renewed 8 Dec -> due 22 Dec. URD-5 #1 to Hamza 10 Dec -> due 24 Dec.
    assert items["Books out"] == "3" and items["Overdue"] == "1"
    assert items["Fines if returned today"] == "Rs 5" and items["Due in the next 3 days"] == "0"
    assert r.rows == [["Math 8", "Ayesha Khan", "01-Dec-2026", "15-Dec-2026", 1, "Rs 5"],
                      ["Sci-7", "Bilal", "25-Nov-2026", "22-Dec-2026", "", ""],
                      ["URD-5 #1", "Hamza", "10-Dec-2026", "24-Dec-2026", "", ""]]


def test_late_return_writes_the_fine_into_the_book(tmp_path):
    p = library(tmp_path)
    lines = p.read_text(encoding="utf-8-sig").splitlines()
    # URD-5 #1 was due 4 Dec (20 Nov + 14) and came back 6 Dec: 2 days x Rs 5 = Rs 10
    assert lines[4] == "06-Dec-2026,Returned,URD-5 #1,Ayesha Khan,,10,"
    assert lines[5] == "08-Dec-2026,Renewed,Sci-7,Bilal,22-Dec-2026,,"
    h = core.run(form(p, action=core.HISTORY, book="AYESHA KHAN"), TODAY)
    items = dict(h.items)
    assert items["Ayesha Khan"] == "Math 8 with Ayesha Khan, due 15-Dec-2026 (1 day(s) late)"
    assert items["Times issued"] == "2" and items["Returned late"] == "1" and items["Fines charged"] == "Rs 10"
    assert h.rows[2][:7] == ["06-Dec-2026", "Returned", "URD-5 #1", "Ayesha Khan", "04-Dec-2026", 2, "Rs 10"]
    r = core.run(form(p, action=core.RETURN, book="Math 8", fine="0"), TODAY)
    assert r.items[0] == ("Done", "Row 8: Math 8 returned by Ayesha Khan, 1 day(s) late.")
    assert dict(r.items)["Books out"] == "2"


def test_bad_input_is_refused_and_nothing_is_written(tmp_path):
    p = library(tmp_path)
    before = p.read_bytes()
    with pytest.raises(InputError, match="already out with Ayesha Khan"):
        core.run(form(p, action=core.ISSUE, book="MATH 8", borrower="Sara"), TODAY)
    with pytest.raises(InputError, match="Did you mean Sci-7"):
        core.run(form(p, action=core.RETURN, book="Sci 7"), TODAY)
    with pytest.raises(InputError, match="1 day\\(s\\) overdue"):
        core.run(form(p, action=core.RENEW, book="Math 8"), TODAY)
    with pytest.raises(InputError, match="limit is 1"):
        core.run(form(p, action=core.ISSUE, book="Eng 6", borrower="Hamza", max_books="1"), TODAY)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, fine="five"), TODAY)
    with pytest.raises(InputError, match="at least 1"):
        core.run(form(p, action=core.ISSUE, book="Eng 6", borrower="Sara", loan_days="0"), TODAY)
    with pytest.raises(InputError, match="Enter the borrower"):
        core.run(form(p, action=core.ISSUE, book="Eng 6"), TODAY)
    with pytest.raises(InputError, match="future"):
        core.run(form(p, action=core.ISSUE, book="Eng 6", borrower="Sara", date="17-12-2026"), TODAY)
    with pytest.raises(InputError, match="not Bilal"):
        core.run(form(p, action=core.RETURN, book="Math 8", borrower="Bilal"), TODAY)
    with pytest.raises(InputError, match="after 09-Dec-2026"):
        core.run(form(p, action=core.RETURN, book="URD-5 #1", date="09-12-2026"), TODAY)
    assert p.read_bytes() == before


def test_rows_edited_in_excel_are_checked(tmp_path):
    p = tmp_path / "lib.csv"
    p.write_text("Date,Entry,Book,Borrower,Due date,Fine,Note\n01-12-2026,Issued,A,Ali,15-12-2026,,\n"
                 "02-12-2026,Issued,a,Sara,16-12-2026,,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 3 of the book: a is issued again, but it is still out with Ali"):
        core.run(form(p), TODAY)
    p.write_text("Date,Entry,Book,Borrower,Due date,Fine,Note\n01-12-2026,Returned,A,,,,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of the book: A is returned, but it is not out"):
        core.run(form(p), TODAY)
    p.write_text("Date,Entry,Book,Borrower,Due date,Fine,Note\n05-12-2026,Issued,A,Ali,01-12-2026,,\n", encoding="utf-8")
    with pytest.raises(InputError, match="before 05-Dec-2026"):
        core.run(form(p), TODAY)


def test_empty_library_and_spec(tmp_path):
    p = tmp_path / "new.csv"
    with pytest.raises(InputError, match="no book at"):
        core.run(form(p), TODAY)
    r = core.run(form(p, action=core.ISSUE, book="Eng 6", borrower="Sara", date="16-12-2026", loan_days="7"), TODAY)
    assert r.items[0] == ("Done", "Row 2: Eng 6 issued to Sara, due back 23-Dec-2026 (7 days).")
    ids = {i.id for i in app.SPEC["inputs"]}
    assert ids == {"book_file", "action", "book", "borrower", "date", "loan_days", "fine", "max_books", "note"}
