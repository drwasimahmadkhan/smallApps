from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
BOOK = """Sale no,Date,Item,Qty,Rate,Discount,Amount,Payment,Note
1,14-Dec-2026,Bread,2,150,0,300,Cash,
2,14-Dec-2026,Milk 1L,3,210,30,600,Card,
3,15-Dec-2026,bread,1,150,,150,JazzCash,
4,15-Dec-2026,Rice,2.5,380,0,950,cash,
5,16-Dec-2026,Sugar,1.25,165,0,206.25,udhaar,Hina
"""


def book(tmp_path, body=BOOK):
    p = tmp_path / "sales.csv"
    p.write_text(body, encoding="utf-8", newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "item": "", "qty": "1", "rate": "", "discount": "0",
         "payment": "Cash", "date": "", "note": "", "start": "", "end": "", "group": "Day"}
    v.update(kw)
    return v


def test_daily_totals_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    items = dict(r.items)
    # 14 Dec: 2 x 150 + (3 x 210 - 30) = 900; 15 Dec: 150 + 2.5 x 380 = 1,100; 16 Dec: 1.25 x 165 = 206.25
    assert items["Total sales"] == "Rs 2,206.25"
    assert items["Number of sales"] == "5"
    assert items["Average per day with sales"] == "Rs 735.42"  # 2,206.25 / 3 = 735.4166...
    assert items["Best day"] == "15-Dec-2026: Rs 1,100"
    assert items["Cash sales"] == "Rs 1,250" and items["Sold on credit (udhaar)"] == "Rs 206.25"
    assert [row[0] for row in r.rows] == ["14-Dec-2026", "15-Dec-2026", "16-Dec-2026"]
    assert r.rows[0][1:6] == [2, "5", "Rs 930", "Rs 30", "Rs 900"]


def test_totals_by_item_and_dates(tmp_path):
    r = core.run(form(book(tmp_path), group="Item"), TODAY)
    # biggest first; shares of 2,206.25: rice 950 = 43.1%, milk 600 = 27.2%, bread 450 = 20.4%, sugar = 9.3%
    assert [(row[0], row[1], row[2], row[5], row[6]) for row in r.rows] == [
        ("Rice", 1, "2.5", "Rs 950", "43.1%"), ("Milk 1L", 1, "3", "Rs 600", "27.2%"),
        ("Bread", 2, "3", "Rs 450", "20.4%"), ("Sugar", 1, "1.25", "Rs 206.25", "9.3%")]
    r = core.run(form(book(tmp_path), start="15-12-2026", end="16-12-2026", group="Payment method"), TODAY)
    assert dict(r.items)["Total sales"] == "Rs 1,306.25"
    assert {row[0] for row in r.rows} == {"Cash", "JazzCash / Easypaisa", "Credit (udhaar)"}


def test_add_sale_numbers_and_rounds(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.ADD, item="Eggs (dozen)", qty="1.5", rate="10.01", date="16-12-2026",
                      start="16-12-2026"), TODAY)
    # 1.5 x 10.01 = 15.015 -> 15.02 (half up); next sale number after 5 is 6
    assert "Added sale no. 6 to row 7" in r.note
    assert p.read_text(encoding="utf-8").splitlines()[-1] == "6,16-Dec-2026,Eggs (dozen),1.5,10.01,0,15.02,Cash,"
    assert dict(r.items)["Total sales"] == "Rs 221.27"
    # two identical sales are normal in a shop and are both kept (they get different numbers)
    core.run(form(p, action=core.ADD, item="Eggs (dozen)", qty="1.5", rate="10.01", date="16-12-2026"), TODAY)
    assert p.read_text(encoding="utf-8").splitlines()[-1].startswith("7,16-Dec-2026,Eggs (dozen)")


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="valid number for Qty"):
        core.run(form(p, action=core.ADD, item="Tea", qty="two", rate="50"), TODAY)
    with pytest.raises(InputError, match="greater than 0"):
        core.run(form(p, action=core.ADD, item="Tea", qty="0", rate="50"), TODAY)
    with pytest.raises(InputError, match="3 decimals"):
        core.run(form(p, action=core.ADD, item="Tea", qty="0.0001", rate="50"), TODAY)
    with pytest.raises(InputError, match="discount"):
        core.run(form(p, action=core.ADD, item="Tea", rate="50", discount="60"), TODAY)
    with pytest.raises(InputError, match="From date is after"):
        core.run(form(p, start="16-12-2026", end="1-12-2026"), TODAY)
    with pytest.raises(InputError, match="no sales in the chosen dates"):
        core.run(form(p, start="1-1-2025", end="31-1-2025"), TODAY)
    with pytest.raises(InputError, match="Enter the rate"):
        core.run(form(p, action=core.ADD, item="Tea", rate=""), TODAY)
    assert p.read_text(encoding="utf-8") == BOOK


def test_edited_rows_that_do_not_add_up_are_reported(tmp_path):
    with pytest.raises(InputError, match="Row 3 of the book: Amount 650 does not match"):
        core.run(form(book(tmp_path, BOOK.replace(",30,600,", ",30,650,"))), TODAY)
    with pytest.raises(InputError, match="Row 2 of the book: Payment \"Cheque\""):
        core.run(form(book(tmp_path, BOOK.replace(",300,Cash,", ",300,Cheque,"))), TODAY)


def test_spec_inputs():
    assert len(app.SPEC["inputs"]) == 12 and app.SPEC["inputs"][-1].options == core.GROUPS
