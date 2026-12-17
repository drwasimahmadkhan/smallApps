from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
BOOK = """Date,Member,Phone,Months,Fee,Note
01-10-2026,Ali Raza,0300-1234567,1,3000,joined
25-10-2026,ali raza,,1,"3,000",paid early
15-11-2026,Sara Khan,0321 7654321,1,3000,
20-11-2026,Bilal,,1,3000,
10-12-2026,Ali Raza,,3,8000,after a gap
31-01-2026,Zara,,1,2500,
"""


def book(tmp_path, body=BOOK):
    p = tmp_path / "gym.csv"
    p.write_text(body, encoding="utf-8", newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.LIST, "member": "", "phone": "", "months": "1", "fee": "", "date": "",
         "note": "", "show": core.ALL, "soon_days": "7", "start": "", "end": ""}
    v.update(kw)
    return v


def test_month_ends_worked_by_hand():
    assert core.last_day(date(2026, 12, 16), 1) == date(2027, 1, 15)
    assert core.last_day(date(2026, 3, 1), 1) == date(2026, 3, 31)
    assert core.last_day(date(2026, 1, 31), 1) == date(2026, 2, 28)   # February is short
    assert core.last_day(date(2028, 1, 31), 1) == date(2028, 2, 29)   # leap year
    assert core.last_day(date(2026, 11, 30), 3) == date(2027, 2, 28)  # 30 Nov + 3 months: Feb has no 30th
    assert core.last_day(date(2026, 10, 1), 12) == date(2027, 9, 30)


def test_members_list_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    items = dict(r.items)
    # Ali: 1 Oct-31 Oct, paid early so 1 Nov-30 Nov, then lapsed and paid 10 Dec for 3 months -> till 9 Mar 2027.
    # Sara: 15 Nov-14 Dec, expired 2 days ago. Bilal: 20 Nov-19 Dec, 3 days left. Zara: 31 Jan-28 Feb 2026.
    assert items["Active members"] == "2 of 4"
    assert items["Expiring within 7 days"] == "1" and items["Expired"] == "2"
    assert items["Fees collected"] == "Rs 22,500"  # 3000+3000+3000+3000+8000+2500
    # 28 Feb to 16 Dec 2026 = 291 days
    assert r.rows[0] == ["Zara", "", "28-Feb-2026", "Expired 291 days ago", "Rs 2,500", "31-Jan-2026"]
    assert r.rows[1] == ["Sara Khan", "0321 7654321", "14-Dec-2026", "Expired 2 days ago", "Rs 3,000", "15-Nov-2026"]
    assert r.rows[2][2:4] == ["19-Dec-2026", "Active, 3 days left"]
    assert r.rows[3] == ["Ali Raza", "0300-1234567", "09-Mar-2027", "Active, 83 days left", "Rs 14,000", "10-Dec-2026"]
    soon = core.run(form(book(tmp_path), show=core.SOON, start="01-11-2026", end="30-11-2026"), TODAY)
    assert [row[0] for row in soon.rows] == ["Zara", "Sara Khan", "Bilal"]
    assert dict(soon.items)["Fees collected (from 01-Nov-2026 to 30-Nov-2026)"] == "Rs 6,000"


def test_history_and_paying_early_adds_after_the_end(tmp_path):
    p = book(tmp_path)
    h = core.run(form(p, action=core.MEMBER, member="ALI RAZA"), TODAY)
    assert [row[3:5] for row in h.rows] == [["01-Oct-2026", "31-Oct-2026"], ["01-Nov-2026", "30-Nov-2026"],
                                            ["10-Dec-2026", "09-Mar-2027"]]
    assert dict(h.items)["Months paid"] == "5"
    # Bilal pays 2 months on 16 Dec while still active till 19 Dec: 20 Dec to 19 Feb 2027.
    r = core.run(form(p, action=core.ADD, member="bilal", months="2", fee="6000", date="16-12-2026"), TODAY)
    assert r.items[0] == ("Bilal", "Active, 65 days left (valid till 19-Feb-2027)")
    assert r.rows[-1][3:5] == ["20-Dec-2026", "19-Feb-2027"]
    assert p.read_text(encoding="utf-8").endswith("31-01-2026,Zara,,1,2500,\n16-Dec-2026,Bilal,,2,6000,\n")


def test_bad_input_is_refused_and_nothing_is_written(tmp_path):
    p = book(tmp_path)
    before = p.read_bytes()
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.ADD, member="Hina", fee="three thousand"), TODAY)
    with pytest.raises(InputError, match="at most 36"):
        core.run(form(p, action=core.ADD, member="Hina", months="48", fee="1000"), TODAY)
    with pytest.raises(InputError, match="whole number"):
        core.run(form(p, action=core.ADD, member="Hina", months="1.5", fee="1000"), TODAY)
    with pytest.raises(InputError, match="not a phone number"):
        core.run(form(p, action=core.ADD, member="Hina", phone="call me", fee="1000"), TODAY)
    with pytest.raises(InputError, match="already the phone of Ali Raza"):
        core.run(form(p, action=core.ADD, member="Hina", phone="+92 300 1234567", fee="1000"), TODAY)
    with pytest.raises(InputError, match="Sara Khan is already in the book"):
        core.run(form(p, action=core.ADD, member="Sara Kahn", fee="3000"), TODAY)
    with pytest.raises(InputError, match="future"):
        core.run(form(p, action=core.ADD, member="Hina", fee="1000", date="01-01-2027"), TODAY)
    with pytest.raises(InputError, match="at least 0"):
        core.run(form(p, action=core.ADD, member="Hina", fee="-500"), TODAY)
    with pytest.raises(InputError, match="Did you mean Bilal"):
        core.run(form(p, action=core.MEMBER, member="Bilaal"), TODAY)
    assert p.read_bytes() == before
    with pytest.raises(InputError, match="Row 3 of the book: Months must be at least 1"):
        core.run(form(book(tmp_path, BOOK.replace(",1,\"3,000\"", ",0,\"3,000\""))), TODAY)


def test_new_book_and_spec(tmp_path):
    p = tmp_path / "new gym.csv"
    r = core.run(form(p, action=core.ADD, member="Hina", phone="0333-1112223", fee="0", date="16-12-2026"), TODAY)
    assert r.items[0] == ("Hina", "Active, 30 days left (valid till 15-Jan-2027)")
    assert "Added to row 2" in r.note
    assert {i.id for i in app.SPEC["inputs"]} == {"book", "action", "member", "phone", "months", "fee", "date",
                                                  "note", "show", "soon_days", "start", "end"}
