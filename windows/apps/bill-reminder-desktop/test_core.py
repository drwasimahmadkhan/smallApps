from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)

BOOK = """Date,Bill,Entry,Amount,Due date,Repeat,Note
01-10-2026,LESCO electricity,Bill added,"8,400",10-10-2026,Monthly,ref 123
08-10-2026,LESCO electricity,Paid,9150,10-10-2026,,
12-11-2026,lesco electricity,Paid,7800,10-11-2026,,
01-11-2026,SNGPL gas,Bill added,2500,20-11-2026,Monthly,
18-11-2026,SNGPL gas,Paid,2500,20-11-2026,,
01-12-2026,PTCL internet,Bill added,4000,16-12-2026,Monthly,
01-12-2026,Car insurance,Bill added,36000,15-03-2027,Yearly,
01-10-2026,School fee,Bill added,15000,05-10-2026,Every 3 months (quarterly),
01-08-2026,Committee,Bill added,10000,31-08-2026,Monthly,BC with neighbours
31-08-2026,Committee,Paid,10000,,,
30-09-2026,Committee,Paid,10000,,,
31-10-2026,Committee,Paid,10000,,,
01-09-2026,Water,Bill added,1200,01-09-2026,Monthly,
01-12-2026,Mobile package,Bill added,1000,01-12-2026,Monthly,
02-12-2026,Mobile package,Paid,1000,01-12-2026,,
01-06-2026,Netflix,Bill added,1100,05-06-2026,Monthly,
01-07-2026,Netflix,Stopped,,,,
"""


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "bill": "", "amount": "", "due": "", "repeat": "Monthly",
         "paid_on": "", "alert": "5", "note": ""}
    v.update(kw)
    return v


def book(tmp_path):
    p = tmp_path / "bills.csv"
    p.write_text(BOOK, encoding="utf-8")
    return p


def test_alerts_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    rows = {row[0]: row for row in r.rows}
    # LESCO paid twice -> next due 10 Dec, 6 days late.
    assert rows["LESCO electricity"][1:3] == ["10-Dec-2026", "OVERDUE by 6 days"]
    assert rows["LESCO electricity"][5] == "12-Nov-2026, Rs 7,800"
    # Water never paid since 1 Sep: 1 Sep, 1 Oct, 1 Nov, 1 Dec unpaid; 29 + 31 + 30 + 16 = 106 days.
    assert rows["Water"][2] == "OVERDUE by 106 days, 4 due dates unpaid"
    # School fee quarterly from 5 Oct: 26 + 30 + 16 = 72 days late, next quarter (5 Jan) not yet due.
    assert rows["School fee"][2] == "OVERDUE by 72 days"
    # Committee on the 31st: paid Aug, Sep (30th), Oct -> November's falls on the 30th.
    assert rows["Committee"][1] == "30-Nov-2026"
    assert rows["PTCL internet"][2] == "DUE TODAY" and rows["SNGPL gas"][2] == "Due in 4 days"
    assert rows["Car insurance"][2] == "in 89 days" and "Netflix" not in rows
    assert [row[0] for row in r.rows] == ["Water", "School fee", "Committee", "LESCO electricity", "PTCL internet",
                                          "SNGPL gas", "Mobile package", "Car insurance"]
    items = dict(r.items)
    assert items["Needs paying now"] == "6 bills"
    # 1,200 x 4 + 15,000 + 10,000 + 8,400 = 38,200
    assert items["Overdue"] == "4 (Rs 38,200 at the usual amounts)"
    assert items["Due in the next 5 days"] == "2 (Rs 6,500)"
    assert items["Paid this month"] == "Rs 1,000"
    # 8,400 + 2,500 + 4,000 + 36,000/12 + 15,000/3 + 10,000 + 1,200 + 1,000 = 35,100
    assert items["All bills, per month (about)"] == "Rs 35,100"


def test_pay_add_and_stop(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.PAY, bill="water", amount="1,180"), TODAY)
    assert r.note.startswith("Marked Water paid (Rs 1,180) for the due date 01-Sep-2026.")
    assert {row[0]: row[2] for row in r.rows}["Water"] == "OVERDUE by 76 days, 3 due dates unpaid"
    assert p.read_text(encoding="utf-8").splitlines()[-1] == "16-Dec-2026,Water,Paid,1180,01-Sep-2026,,"
    r = core.run(form(p, action=core.PAY, bill="PTCL internet", paid_on="15-12-2026"), TODAY)
    assert {row[0]: row[1:3] for row in r.rows}["PTCL internet"] == ["16-Jan-2027", "in 31 days"]
    assert dict(r.items)["Paid this month"] == "Rs 6,180"      # 1,000 + 1,180 + 4,000 (usual amount)
    q = tmp_path / "new.csv"
    r = core.run(form(q, action=core.ADD, bill="K-Electric", amount="Rs 6,000/-", due="31-01-2027"), TODAY)
    assert r.rows == [["K-Electric", "31-Jan-2027", "in 46 days", "Rs 6,000", "Monthly", "never", ""]]
    core.run(form(q, action=core.PAY, bill="k-electric"), TODAY)
    assert core.state(core.load(q)["k-electric"], TODAY)["next"] == date(2027, 2, 28)   # 31 Jan -> 28 Feb
    r = core.run(form(q, action=core.ADD, bill="Fridge repair", amount="3500", due="20-12-2026",
                      repeat="One time only"), TODAY)
    core.run(form(q, action=core.PAY, bill="Fridge repair"), TODAY)
    with pytest.raises(InputError, match="already paid"):
        core.run(form(q, action=core.PAY, bill="Fridge repair"), TODAY)
    r = core.run(form(q, action=core.STOP, bill="K-Electric"), TODAY)
    assert [row[0] for row in r.rows] == ["Fridge repair"] and r.rows[0][2] == "Paid (one-time bill)"


def test_alert_window(tmp_path):
    r = core.run(form(book(tmp_path), alert="0"), TODAY)
    assert dict(r.items)["Due in the next 0 days"] == "1 (Rs 4,000)"      # only PTCL, due today
    r = core.run(form(book(tmp_path), alert="20"), TODAY)
    # PTCL today 4,000 + gas 20 Dec 2,500 + mobile 1 Jan (16 days) 1,000; insurance (89 days) stays out
    assert dict(r.items)["Due in the next 20 days"] == "3 (Rs 7,500)"


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="already a bill"):
        core.run(form(p, action=core.ADD, bill="water", amount="100", due="01-01-2027"), TODAY)
    with pytest.raises(InputError, match="Did you mean SNGPL gas"):
        core.run(form(p, action=core.PAY, bill="sngpl gaz"), TODAY)
    with pytest.raises(InputError, match="greater than 0"):
        core.run(form(p, action=core.ADD, bill="X", amount="0", due="01-01-2027"), TODAY)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.ADD, bill="X", amount="abc", due="01-01-2027"), TODAY)
    with pytest.raises(InputError, match="not a date"):
        core.run(form(p, action=core.ADD, bill="X", amount="100", due="30-02-2027"), TODAY)
    with pytest.raises(InputError, match="more than a year ago"):
        core.run(form(p, action=core.ADD, bill="X", amount="100", due="01-01-2020"), TODAY)
    with pytest.raises(InputError, match="in the future"):
        core.run(form(p, action=core.PAY, bill="Water", paid_on="20-12-2026"), TODAY)
    with pytest.raises(InputError, match="Alert me"):
        core.run(form(p, alert="-1"), TODAY)
    with pytest.raises(InputError, match="no bill book"):
        core.run(form(tmp_path / "none.csv"), TODAY)
    p.write_text("Date,Bill,Entry,Amount,Due date,Repeat,Note\n01-12-2026,Gas,Paid,100,,,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of the book"):
        core.run(form(p), TODAY)


def test_spec_matches_catalog():
    assert app.SPEC["name"] == "Bill Reminder (desktop)" and app.SPEC["tagline"] == "Recurring bill alerts"


def test_notes_starting_with_plus_or_equals_are_kept_safely(tmp_path):
    # a phone number or "=" note is accepted now; the book stores it with a leading ' so Excel never runs it
    q = tmp_path / "bills.csv"
    core.run(form(q, action=core.ADD, bill="Committee", amount="8,400", due="31-12-2026",
                  note="+92 300 1234567 (collector)"), TODAY)
    core.run(form(q, action=core.PAY, bill="committee", amount="8,400", paid_on="16-12-2026", note="=paid by JazzCash"),
             TODAY)
    lines = q.read_text(encoding="utf-8-sig").splitlines()
    assert lines[1] == "16-Dec-2026,Committee,Bill added,8400,31-Dec-2026,Monthly,'+92 300 1234567 (collector)"
    assert lines[2] == "16-Dec-2026,Committee,Paid,8400,31-Dec-2026,,'=paid by JazzCash"
    r = core.run(form(q), TODAY)
    assert r.rows == [["Committee", "31-Jan-2027", "in 46 days", "Rs 8,400", "Monthly", "16-Dec-2026, Rs 8,400",
                       "+92 300 1234567 (collector)"]]          # paid early: next is 31 Jan (16 Dec + 46 days)
    assert dict(r.items)["Paid this month"] == "Rs 8,400"


def test_an_unquoted_grouped_amount_is_refused_not_misread(tmp_path):
    # "9,150" typed in Notepad without quotes would be split into 9 and 150: the payment would read as Rs 9
    p = tmp_path / "bills.csv"
    p.write_text("Date,Bill,Entry,Amount,Due date,Repeat,Note\n01-10-2026,LESCO,Bill added,8400,10-10-2026,Monthly,\n"
                 "08-10-2026,LESCO,Paid,9,150,10-10-2026,,\n", encoding="utf-8")
    with pytest.raises(InputError, match=r"Row 3 of the book has 8 values .*8,400"):
        core.run(form(p), TODAY)
    p.write_text("Date,Bill,Entry,Amount,Due date,Repeat,Note\n01-10-2026,LESCO,Bill added,\"8,400\",10-10-2026,"
                 "Monthly,\n08-10-2026,LESCO,Paid,\"9,150\",10-10-2026,,\n", encoding="utf-8")
    r = core.run(form(p), TODAY)
    assert r.rows[0][3] == "Rs 8,400" and r.rows[0][5] == "08-Oct-2026, Rs 9,150"
