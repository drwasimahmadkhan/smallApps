from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)
BOOK = """Date,Medicine,Batch,Expiry,Entry,Qty,Cost,Supplier,Note
01-06-2026,Panadol 500mg (strip),B123,01/2027,Stock in,50,30,Ali Pharma,
01-06-2026,Panadol 500mg (strip),B200,12/2027,Stock in,100,32,Ali Pharma,
01-07-2026,Augmentin 625 (strip),A77,Nov-2026,Stock in,20,450,Muller,
01-07-2026,Brufen syrup,X1,15-03-2027,Stock in,10,120,,
10-12-2026,panadol 500mg (strip),,,Sold,30,,,
12-12-2026,Brufen syrup,X1,,Count,8,,,
"""


def book(tmp_path, body=BOOK):
    p = tmp_path / "stock.csv"
    p.write_text(body, encoding="utf-8")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.REPORT, "days": "90", "show": core.SHOWS[0], "find": "", "medicine": "",
         "batch": "", "expiry": "", "qty": "", "cost": "", "supplier": "", "date": "", "note": ""}
    v.update(kw)
    return v


def test_expiry_months_end_on_the_last_day():
    assert core.expiry("01/2027") == date(2027, 1, 31)
    assert core.expiry("Feb-28") == date(2028, 2, 29)            # 2028 is a leap year
    assert core.expiry("2026-11") == date(2026, 11, 30)
    assert core.expiry("15-03-2027") == date(2027, 3, 15)


def test_report_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    # Augmentin Nov-2026 = 30 Nov: expired 17 days ago, 20 x 450 = 9,000.
    # Panadol: 30 sold leave B123 (it expires first): 20 left, to 31 Jan 2027 = 45 days, 20 x 30 = 600.
    # Brufen counted 8, 15 Mar 2027 = 14 + 31 + 28 + 15 = 88 days, 8 x 120 = 960. B200 (Dec 2027) is fine.
    assert [row[:5] for row in r.rows] == [["Augmentin 625 (strip)", "A77", "30-Nov-2026", -17, 20],
                                          ["Panadol 500mg (strip)", "B123", "31-Jan-2027", 45, 20],
                                          ["Brufen syrup", "X1", "15-Mar-2027", 88, 8]]
    assert r.rows[0][6:] == ["Rs 9,000", "Muller", "Expired: take off the shelf"]
    items = dict(r.items)
    assert items["Expired batches"] == "1 worth Rs 9,000"
    assert items["Expiring within 90 days"] == "2 worth Rs 1,560"
    assert items["Stock value at cost"] == "Rs 13,760"          # + B200 100 x 32 = 3,200
    allb = core.run(form(book(tmp_path), show=core.SHOWS[1], days="30"), TODAY)
    assert allb.rows[-1][:4] == ["Panadol 500mg (strip)", "B200", "31-Dec-2027", 379] and allb.rows[-1][-1] == "OK"
    assert dict(allb.items)["Expiring within 30 days"] == "0 worth Rs 0"


def test_add_stock_sell_by_batch_and_average_cost(tmp_path):
    p = book(tmp_path)
    core.run(form(p, action="Add: Stock in", medicine="PANADOL 500MG (STRIP)", batch="B200", expiry="12/2027",
                  qty="50", cost="35", supplier="Ali Pharma"), TODAY)
    r = core.run(form(p, action="Add: Sold / removed", medicine="panadol 500mg (strip)", batch="B200", qty="60"), TODAY)
    assert "60 of Panadol 500mg (strip)" in r.note                 # one spelling is kept
    r = core.run(form(p, show=core.SHOWS[1], find="b200"), TODAY)
    # B200: 100 at 32 + 50 at 35 = 4,950 for 150, average 33; 90 left = 2,970.
    assert r.rows == [["Panadol 500mg (strip)", "B200", "31-Dec-2027", 379, 90, "Rs 33", "Rs 2,970", "Ali Pharma", "OK"]]


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="only 20 in stock"):
        core.run(form(p, action="Add: Sold / removed", medicine="Augmentin 625 (strip)", qty="21"), TODAY)
    with pytest.raises(InputError, match="Did you mean Panadol 500mg"):
        core.run(form(p, action="Add: Sold / removed", medicine="Panadol 500 mg (strip)", qty="1"), TODAY)
    with pytest.raises(InputError, match="was entered before with expiry 31-Jan-2027"):
        core.run(form(p, action="Add: Stock in", medicine="Panadol 500mg (strip)", batch="B123", expiry="02/2027",
                      qty="5"), TODAY)
    with pytest.raises(InputError, match="not a month"):
        core.run(form(p, action="Add: Stock in", medicine="Flagyl", batch="F1", expiry="13/2027", qty="5"), TODAY)
    with pytest.raises(InputError, match="whole number"):
        core.run(form(p, action="Add: Stock in", medicine="Flagyl", batch="F1", expiry="03/2027", qty="2.5"), TODAY)
    with pytest.raises(InputError, match="Enter the expiry"):
        core.run(form(p, action="Add: Stock in", medicine="Flagyl", batch="F1", qty="5"), TODAY)
    with pytest.raises(InputError, match="valid number for Expiring within"):
        core.run(form(p, days="soon"), TODAY)
    assert len(p.read_text(encoding="utf-8").splitlines()) == 7     # nothing was added
    assert app.SPEC["tagline"] == "Medicines nearing expiry"
