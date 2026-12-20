from datetime import date
from fractions import Fraction
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
HEAD = "Date,Order no,Entry,Customer,Phone,Garment,Measurements,Price,Paid,Delivery date,Status,Note\n"
BOOK = HEAD + """01-12-2026,1,New order,Ali Raza,0300-1234567,Shalwar kameez,"Length 40, Chest 21, Waist 19.5, Collar 15.75",2500,1000,10-12-2026,Received,
03-12-2026,2,New order,Usman,,Waistcoat,"Length 27, Chest 20.5, Shoulder 17",4000,2000,18-12-2026,Cutting,
10-12-2026,1,Update,Ali Raza,,,,,1500,,Delivered,
12-12-2026,3,New order,Ali Raza,03001234567,Shalwar kameez,"Length 40.5, Chest 21.5, Waist 20, Collar 16",2800,800,15-12-2026,Stitching,
14-12-2026,4,New order,Hamza,,Kurta,"Length 38, Chest 20",1800,,17-12-2026,Received,
"""


def book(tmp_path, body=BOOK, name="tailor.csv"):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8", newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "order": "", "customer": "", "phone": "", "garment": "Shalwar kameez",
         "measurements": "", "price": "", "paid": "", "due": "", "status": core.KEEP, "date": "", "note": "",
         "view": "Open orders"}
    v.update(kw)
    return v


def test_measurements_are_read_like_a_tailor_writes_them():
    ms = core.parse_measurements("Length 40, Chest: 21 1/2\nWaist=19.5 in; Collar 15¾, Bottom 7\"")
    assert ms == [("Length", 40), ("Chest", Fraction(43, 2)), ("Waist", Fraction(39, 2)), ("Collar", Fraction(63, 4)),
                  ("Bottom", 7)]
    assert core.display(ms) == "Length 40, Chest 21½, Waist 19½, Collar 15¾, Bottom 7"
    assert core.store(ms) == "Length 40, Chest 21.5, Waist 19.5, Collar 15.75, Bottom 7"


def test_open_orders_and_deliveries_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    items = dict(r.items)
    # open: #3 due 15 Dec (late), #4 due 17 Dec, #2 due 18 Dec; #1 was delivered and paid 1,000 + 1,500 = 2,500
    assert items["Open orders"] == "3" and items["Late"] == "1" and items["Due today or tomorrow"] == "1"
    assert items["Balance to collect"] == "Rs 5,800"  # 2,000 + 1,800 + 2,000
    assert [(row[0], row[5], row[9]) for row in r.rows] == [("3", "1 day late", "Rs 2,000"),
                                                             ("4", "1 day left", "Rs 1,800"),
                                                             ("2", "2 days left", "Rs 2,000")]
    d = core.run(form(book(tmp_path), view="Deliveries per day"), TODAY)
    assert d.rows == [["15-Dec-2026", "late", 1, "Ali Raza (Shalwar kameez)"],
                      ["17-Dec-2026", "tomorrow", 1, "Hamza (Kurta)"],
                      ["18-Dec-2026", "in 2 days", 1, "Usman (Waistcoat)"]]


def test_find_measurements_by_phone_and_reuse_them(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.FIND, phone="+92 300 1234567"), TODAY)
    assert r.items[0] == ("Ali Raza", "2 order(s), phone 0300-1234567")
    assert r.items[1] == ("Shalwar kameez", "Length 40½, Chest 21½, Waist 20, Collar 16")  # the newer order 3
    # a new order with no measurements typed copies the customer's last ones for that garment
    r = core.run(form(p, action=core.ADD, customer="ali raza", phone="0300 1234567", price="3,000", paid="1000",
                      due="24-12-2026", date="16-12-2026"), TODAY)
    assert "Measurements copied from order 3 of 12-Dec-2026" in r.note
    assert "Added order 5 in row 7 (Received)" in r.note
    assert p.read_text(encoding="utf-8").splitlines()[-1] == (
        '16-Dec-2026,5,New order,ali raza,0300-1234567,Shalwar kameez,"Length 40.5, Chest 21.5, Waist 20, Collar 16",'
        "3000,1000,24-Dec-2026,Received,")
    r = core.run(form(p, action=core.CHANGE, order="3", status="Delivered", paid="2000", date="16-12-2026"), TODAY)
    assert dict(r.items)["Late"] == "0" and dict(r.items)["Balance to collect"] == "Rs 5,800"  # -2,000 +2,000 new


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="none from before for Hamza \\(Shalwar kameez\\)"):
        core.run(form(p, action=core.ADD, customer="Hamza", price="2000", due="20-12-2026"), TODAY)
    with pytest.raises(InputError, match="should be a name and a measurement"):
        core.run(form(p, action=core.ADD, customer="Zain", measurements="Chest 2O", price="2000", due="20-12-2026"),
                 TODAY)
    with pytest.raises(InputError, match="at most 120 inches"):
        core.run(form(p, action=core.ADD, customer="Zain", measurements="Length 400", price="2000",
                      due="20-12-2026"), TODAY)
    with pytest.raises(InputError, match="advance .* is more than the price"):
        core.run(form(p, action=core.ADD, customer="Zain", measurements="Length 40", price="2000", paid="2500",
                      due="20-12-2026"), TODAY)
    with pytest.raises(InputError, match="more than its price"):
        core.run(form(p, action=core.CHANGE, order="2", paid="2001"), TODAY)
    with pytest.raises(InputError, match="name or phone"):
        core.run(form(p, action=core.FIND), TODAY)
    with pytest.raises(InputError, match="Did you mean Usman"):
        core.run(form(p, action=core.FIND, customer="Usmaan"), TODAY)
    assert p.read_text(encoding="utf-8") == BOOK


def test_spec_inputs():
    assert app.SPEC["inputs"][6].type == "multiline" and app.SPEC["inputs"][10].options[0] == "(no change)"
