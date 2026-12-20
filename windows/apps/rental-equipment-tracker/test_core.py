from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)
BOOK = """Date,Rental no,Entry,Customer,Phone,Item,Qty,Rate,Due date,Amount,Note
01-12-2026,R-1,Rent out,Ali Raza,0300-1234567,Chairs,100,20,03-12-2026,5000,
01-12-2026,R-1,Rent out,,,Tables,10,150,03-12-2026,,
03-12-2026,R-1,Return,,,chairs,100,,,,
05-12-2026,R-1,Return,,,Tables,6,,,,
05-12-2026,R-1,Extra charge,,,Tables,,,,800,one table broken
10-12-2026,R-2,Rent out,Sara Khan,,Generator 5 kVA,1,3000,12-12-2026,10000,
"""


def book(tmp_path, body=BOOK):
    p = tmp_path / "rentals.csv"
    p.write_text(body, encoding="utf-8")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.DUE, "rental": "", "customer": "", "phone": "", "item": "", "qty": "",
         "rate": "", "due": "", "amount": "", "date": "", "note": ""}
    v.update(kw)
    return v


def test_items_out_and_balances_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    # R-1: chairs 100 x 20 x 2 days = 4,000; 6 tables x 150 x 4 days = 3,600; 4 tables still out
    # 16 days = 9,600; + 800 damage - 5,000 deposit = 13,000.  R-2: 3,000 x 7 days - 10,000 = 11,000.
    assert r.rows == [
        ["R-1", "Ali Raza", "0300-1234567", "Tables", 4, "01-Dec-2026", "03-Dec-2026", 14, "Rs 13,000 to collect"],
        ["R-2", "Sara Khan", "", "Generator 5 kVA", 1, "10-Dec-2026", "12-Dec-2026", 5, "Rs 11,000 to collect"]]
    items = dict(r.items)
    assert items["Items out now"] == "5"
    assert items["Late (past due date)"] == "5 in 2 rental(s)"
    assert items["Total to collect"] == "Rs 24,000"


def test_bill_return_rest_and_refund(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.STATEMENT, rental="r1"), TODAY)
    assert r.items[0] == ("R-1 Ali Raza", "Rs 13,000 to collect")
    assert dict(r.items)["Rent"] == "Rs 17,200 (so far)"
    assert r.rows[0] == ["Chairs", 100, "01-Dec-2026", "03-Dec-2026", 2, "Rs 20", "Rs 4,000", "back"]
    # Generator back today (empty qty = all), Sara pays nothing more: 21,000 - 10,000 = 11,000.
    r = core.run(form(p, action="Add: Return", rental="R-2", item="generator 5 kva"), TODAY)
    assert r.items[0] == ("R-2 Sara Khan", "Rs 11,000 to collect")
    assert dict(r.items)["Items still out"] == "none, all back"
    assert p.read_text(encoding="utf-8").splitlines()[-1] == "17-Dec-2026,R-2,Return,,,Generator 5 kVA,1,,,,"
    r = core.run(form(p, action="Add: Payment", rental="R-2", amount="12000"), TODAY)
    assert r.items[0] == ("R-2 Sara Khan", "Rs 1,000 to refund")


def test_new_rental_same_day_counts_one_day(tmp_path):
    p = tmp_path / "new.csv"
    r = core.run(form(p, action="Add: Rent out", customer="Hina", item="Drill machine", qty="2", rate="500",
                      due="17-12-2026", amount="0"), TODAY)
    assert r.items[0] == ("R-1 Hina", "Rs 1,000 to collect")     # 2 x 500 x 1 day (same day)
    r = core.run(form(p, action="Add: Rent out", customer="Bilal", item="Ladder", qty="1", rate="200",
                      due="20-12-2026", date="15-12-2026"), TODAY)
    assert r.items[0][0] == "R-2 Bilal" and dict(r.items)["Rent"] == "Rs 400 (so far)"   # 2 days so far
    r = core.run(form(p, action=core.ALL), TODAY)
    assert [row[0] for row in r.rows] == ["R-2", "R-1"]


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="only 4 of rental R-1 are out"):
        core.run(form(p, action="Add: Return", rental="R-1", item="Tables", qty="5"), TODAY)
    with pytest.raises(InputError, match="No Chairs of rental R-1 is out"):
        core.run(form(p, action="Add: Return", rental="R-1", item="Chairs"), TODAY)
    with pytest.raises(InputError, match="no rental R-9"):
        core.run(form(p, action="Add: Payment", rental="R-9", amount="100"), TODAY)
    with pytest.raises(InputError, match="before the date out"):
        core.run(form(p, action="Add: Rent out", customer="X", item="Tent", qty="1", rate="100", due="01-12-2026"), TODAY)
    with pytest.raises(InputError, match="whole number"):
        core.run(form(p, action="Add: Rent out", customer="X", item="Tent", qty="1.5", rate="100", due="20-12-2026"), TODAY)
    with pytest.raises(InputError, match="belongs to Ali Raza"):
        core.run(form(p, action="Add: Rent out", rental="R-1", customer="Sara", item="Tent", qty="1", rate="1",
                      due="20-12-2026"), TODAY)
    with pytest.raises(InputError, match="in the future"):
        core.run(form(p, action="Add: Payment", rental="R-1", amount="100", date="18-12-2026"), TODAY)
    with pytest.raises(InputError, match="Row 4 of the book: 101 chairs returned"):
        core.run(form(book(tmp_path, BOOK.replace("chairs,100", "chairs,101"))), TODAY)
    assert app.SPEC["tagline"] == "Items rented and due back"
