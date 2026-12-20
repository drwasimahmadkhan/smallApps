from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
HEAD = "Date,Order no,Entry,Customer,Phone,Details,Amount,Paid,Due date,Status,Note\n"
BOOK = HEAD + """01-12-2026,1,New order,Ali Raza,0300-1234567,Wedding cake 3 kg,9000,3000,10-12-2026,New,
05-12-2026,2,New order,Sara Khan,3211234567,50 printed cards,4000,,18-12-2026,New,
08-12-2026,1,Update,Ali Raza,,,,,,In progress,
10-12-2026,1,Update,Ali Raza,,,,6000,,Delivered,
12-12-2026,3,New order,Bilal,,Sofa repair,15000,5000,15-12-2026,In progress,
14-12-2026,4,New order,Hina,,Curtains,7500,2500,16-12-2026,Ready,
15-12-2026,2,Update,Sara Khan,,,,1000,17-12-2026,In progress,
"""


def book(tmp_path, body=BOOK, name="orders.csv"):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8", newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "order": "", "customer": "", "phone": "", "details": "",
         "amount": "", "paid": "", "due": "", "status": core.KEEP, "date": "", "note": "", "view": "Open orders"}
    v.update(kw)
    return v


def test_open_orders_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    items = dict(r.items)
    # open: #2 (due moved to 17 Dec), #3 (due 15 Dec, late), #4 (due today); #1 was delivered
    assert items["Open orders"] == "3" and items["Late"] == "1"
    assert items["Due today or tomorrow"] == "2"
    # 4,000 - 1,000 + 15,000 - 5,000 + 7,500 - 2,500 = 18,000 (Ali paid 3,000 + 6,000 = 9,000 in full)
    assert items["Balance to collect"] == "Rs 18,000"
    assert items["Advance received on open orders"] == "Rs 8,500"
    assert [(row[0], row[5], row[9]) for row in r.rows] == [("3", "1 day late", "Rs 10,000"),
                                                             ("4", "due today", "Rs 5,000"),
                                                             ("2", "1 day left", "Rs 3,000")]
    # Excel dropped the leading 0 of Sara's number: it is shown as a mobile again
    assert r.rows[2][2] == "0321-1234567"


def test_other_views(tmp_path):
    p = book(tmp_path)
    assert [row[0] for row in core.run(form(p, view="Late orders"), TODAY).rows] == ["3"]
    rows = core.run(form(p, view="All orders"), TODAY).rows
    assert rows[-1][:1] + rows[-1][5:] == ["1", "delivered 10-Dec-2026", "Delivered", "Rs 9,000", "Rs 9,000", "Rs 0"]


def test_add_and_update_orders(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.ADD, customer="Usman", phone="0333 7654321", details="School uniform x2",
                      amount="3,200", paid="1000", due="20-12-2026", date="16-12-2026"), TODAY)
    assert "Added order 5 in row 9 (New)" in r.note
    assert p.read_text(encoding="utf-8").splitlines()[-1] == \
        "16-Dec-2026,5,New order,Usman,0333-7654321,School uniform x2,3200,1000,20-Dec-2026,New,"
    # payment only: the status is kept (Ready), and the balance falls
    r = core.run(form(p, action=core.CHANGE, order="4", paid="5000", date="16-12-2026", view="All orders"), TODAY)
    four = next(row for row in r.rows if row[0] == "4")
    assert four[6:] == ["Ready", "Rs 7,500", "Rs 7,500", "Rs 0"]
    r = core.run(form(p, action=core.CHANGE, order="3", status="Delivered", paid="10000", date="16-12-2026"), TODAY)
    assert dict(r.items)["Open orders"] == "3"  # 2, 4 and the new 5
    assert dict(r.items)["Late"] == "0"


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="already exists"):
        core.run(form(p, action=core.ADD, order="2", customer="X", details="y", amount="5", due="20-12-2026"), TODAY)
    with pytest.raises(InputError, match="more than the price"):
        core.run(form(p, action=core.ADD, customer="X", details="y", amount="500", paid="600", due="20-12-2026"), TODAY)
    with pytest.raises(InputError, match="before the order date"):
        core.run(form(p, action=core.ADD, customer="X", details="y", amount="500", due="1-12-2026"), TODAY)
    with pytest.raises(InputError, match="no order 9"):
        core.run(form(p, action=core.CHANGE, order="9", paid="5"), TODAY)
    with pytest.raises(InputError, match="more than its price"):
        core.run(form(p, action=core.CHANGE, order="3", paid="10001"), TODAY)
    with pytest.raises(InputError, match="not a phone number"):
        core.run(form(p, action=core.ADD, customer="X", phone="call me", details="y", amount="5", due="20-12-2026"),
                 TODAY)
    with pytest.raises(InputError, match="Enter the due date"):
        core.run(form(p, action=core.ADD, customer="X", details="y", amount="5"), TODAY)
    with pytest.raises(InputError, match="before the last entry for order 2 \\(15-Dec-2026\\)"):
        core.run(form(p, action=core.CHANGE, order="2", status="Ready", date="14-12-2026"), TODAY)
    assert p.read_text(encoding="utf-8") == BOOK
    with pytest.raises(InputError, match="Row 3 of the book: update for order 7"):
        core.run(form(book(tmp_path, HEAD + "1-12-2026,1,New order,A,,x,5,,9-12-2026,New,\n"
                                            "2-12-2026,7,Update,A,,,,1,,,\n", "bad.csv")), TODAY)


def test_spec_inputs():
    assert app.SPEC["inputs"][9].options[0] == "(no change)"
