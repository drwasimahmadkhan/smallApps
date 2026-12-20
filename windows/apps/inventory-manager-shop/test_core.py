from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
BOOK = """Date,Item,Entry,Qty,Rate,Note
01-12-2026,Sugar (kg),Stock in (purchase),50,150,
01-12-2026,Sugar (kg),Reorder level,40,,
01-12-2026,Tea 95g (packet),Stock in,24,95,
02-12-2026,Matches (box),purchase,10,20,
03-12-2026,sugar (KG),Stock in,50,160,
05-12-2026,Sugar (kg),Sale,30,180,
10-12-2026,Sugar (kg),Damaged,2,,wet bag
10-12-2026,Tea 95g (packet),sale,4,120,
12-12-2026,Sugar (kg),Stock count,65,,
14-12-2026,Sugar (kg),Sale,25.5,180,
15-12-2026,Matches (box),Sale,10,25,
"""


def book(tmp_path, body=BOOK):
    p = tmp_path / "stock.csv"
    p.write_text(body, encoding="utf-8", newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.LIST, "item": "", "kind": core.SALE, "qty": "", "rate": "", "date": "",
         "note": "", "start": "", "end": ""}
    v.update(kw)
    return v


def test_stock_list_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    # Sugar: 50 @ 150 + 50 @ 160 = 15,500 / 100 = 155 a kg. Sold 30 (cost 4,650), 2 damaged (310), counted 65 when
    # the book said 68 (3 short = 465), sold 25.5 (cost 3,952.50): 39.5 kg left x 155 = 6,122.50, below level 40.
    # Tea: 24 @ 95, sold 4 -> 20 x 95 = 1,900. Matches: 10 bought, 10 sold -> none left.
    assert [row[0] for row in r.rows] == ["Matches (box)", "Sugar (kg)", "Tea 95g (packet)"]
    # sold in the last 30 days: 55.5 kg -> 39.5 x 30 / 55.5 = 21.35 -> 21 days; tea 20 x 30 / 4 = 150 days
    assert r.rows[1] == ["Sugar (kg)", "39.5", "Low", "Rs 155", "Rs 6,122.50", "Rs 180", "55.5", "Rs 9,990", "21"]
    assert r.rows[2] == ["Tea 95g (packet)", "20", "OK", "Rs 95", "Rs 1,900", "Rs 120", "4", "Rs 480", "150"]
    assert r.rows[0][1:3] == ["0", "Out of stock"]
    items = dict(r.items)
    # sales 5,400 + 4,590 + 480 + 250 = 10,720; cost 4,650 + 3,952.50 + 380 + 200 = 9,182.50
    assert items["Stock value now"] == "Rs 8,022.50"
    assert items["Gross profit"] == "Rs 1,537.50 (14.3% of sales)"
    assert items["Short at counts, damaged or used"] == "Rs 775"
    assert items["Low or out of stock"] == "2"


def test_period_earlier_date_and_low_stock(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, start="10-12-2026"), TODAY)
    # from 10 Dec: sales 4,590 + 480 + 250 = 5,320, cost 3,952.50 + 380 + 200 = 4,532.50 -> 787.50 = 14.8%
    assert dict(r.items)["Sales (from 10-Dec-2026)"] == "Rs 5,320"
    assert dict(r.items)["Gross profit"] == "Rs 787.50 (14.8% of sales)"
    r = core.run(form(p, end="05-12-2026"), TODAY)
    # on 5 Dec: sugar 70 x 155 = 10,850 + tea 2,280 + matches 200 = 13,330
    assert dict(r.items)["Stock value on 05-Dec-2026"] == "Rs 13,330"
    low = core.run(form(p, action=core.LOW), TODAY)
    assert low.rows == [["Matches (box)", "0", "not set", "Out of stock", "", "Rs 20", "0"],
                        ["Sugar (kg)", "39.5", "40", "Low", "0.5", "Rs 160", "21"]]
    h = core.run(form(p, action=core.ITEM, item="SUGAR (kg)"), TODAY)
    assert h.rows[5][1:5] == ["Stock count (short 3)", "-3", "", "65"]
    assert dict(h.items)["Sold in the last 30 days"] == "55.5"


def test_adding_entries(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.ADD, item="tea 95G (packet)", qty="2", rate="90", date="16-12-2026"), TODAY)
    assert r.items[0] == ("Done", "Row 13: Sale of 2 Tea 95g (packet) at Rs 90 = Rs 180 (below the average cost of "
                                  "Rs 95). Now 18 in stock.")
    assert p.read_text(encoding="utf-8").splitlines()[-1] == "16-Dec-2026,Tea 95g (packet),Sale,2,90,"
    r = core.run(form(p, action=core.ADD, item="Sugar (kg)", kind=core.STOCK_IN, qty="60", rate="170", date="16-12-2026"), TODAY)
    # 39.5 kg worth 6,122.50 + 60 x 170 = 10,200 -> 16,322.50 / 99.5 = 164.045... -> 164.05
    assert dict(r.items)["Average cost"] == "Rs 164.05"
    new = tmp_path / "new.csv"
    r = core.run(form(new, action=core.ADD, item="Soap", kind=core.STOCK_IN, qty="12", rate="0", date="16-12-2026"), TODAY)
    assert r.items[0] == ("Done", "Row 2: Stock in (purchase) of 12 Soap. Now 12 in stock.")


def test_bad_input_is_refused_and_nothing_is_written(tmp_path):
    p = book(tmp_path)
    before = p.read_bytes()
    with pytest.raises(InputError, match="only 0 in stock"):
        core.run(form(p, action=core.ADD, item="Matches (box)", qty="1", rate="25"), TODAY)
    with pytest.raises(InputError, match="Did you mean Sugar"):
        core.run(form(p, action=core.ADD, item="Sugr (kg)", qty="1", rate="180"), TODAY)
    with pytest.raises(InputError, match="Sugar \\(kg\\) is already in the book"):
        core.run(form(p, action=core.ADD, kind=core.STOCK_IN, item="Sugar (kgs)", qty="1", rate="150"), TODAY)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.ADD, item="Sugar (kg)", qty="two", rate="180"), TODAY)
    with pytest.raises(InputError, match="at most 3 decimals"):
        core.run(form(p, action=core.ADD, item="Sugar (kg)", qty="0.0005", rate="180"), TODAY)
    with pytest.raises(InputError, match="greater than 0"):
        core.run(form(p, action=core.ADD, item="Sugar (kg)", qty="1", rate="0"), TODAY)
    with pytest.raises(InputError, match="at least 0"):
        core.run(form(p, action=core.ADD, item="Sugar (kg)", qty="-5", rate="180"), TODAY)
    with pytest.raises(InputError, match="future"):
        core.run(form(p, action=core.ADD, item="Sugar (kg)", qty="1", rate="180", date="17-12-2026"), TODAY)
    with pytest.raises(InputError, match="From date is after"):
        core.run(form(p, start="15-12-2026", end="01-12-2026"), TODAY)
    assert p.read_bytes() == before
    with pytest.raises(InputError, match="Row 3 of the book: 5 Tea sold on 02-Dec-2026, but only 4 in stock"):
        core.run(form(book(tmp_path, "Date,Item,Entry,Qty,Rate,Note\n01-12-2026,Tea,Stock in,4,95,\n"
                                     "02-12-2026,Tea,Sale,5,120,\n")), TODAY)


def test_spec_matches_inputs():
    assert {i.id for i in app.SPEC["inputs"]} == {"book", "action", "item", "kind", "qty", "rate", "date", "note",
                                                  "start", "end"}
    assert app.SPEC["name"] == "Inventory Manager (shop)" and app.SPEC["tagline"] == "Stock and sales for a small shop"
