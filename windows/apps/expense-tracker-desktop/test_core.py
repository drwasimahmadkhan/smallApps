from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
BOOK = """Date,Category,Amount,Paid by,Note
15-10-2026,Groceries,10000,Cash,
02-11-2026,Groceries,"12,000",Cash,
10-11-2026,Petrol,5000,Card,
14-11-2026,Bills,8500,Bank transfer,K-Electric
20-11-2026,groceries,6000,cash,
28-11-2026,Eating out,3000,Card,
01-12-2026,Groceries,13500,Cash,Imtiaz
05-12-2026,Petrol,5500,JazzCash,
12-12-2026,Bills,9000,Bank transfer,K-Electric
15-12-2026,Medicine,1250.50,Cash,
"""
BUDGET = "Total = 60,000\nGroceries = 25000\nEating out: 4000"


def book(tmp_path, body=BOOK):
    p = tmp_path / "expenses.csv"
    p.write_text(body, encoding="utf-8", newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.MONTH, "category": "", "amount": "", "paid_by": "Cash", "date": "",
         "note": "", "month": "", "budget": "", "find": ""}
    v.update(kw)
    return v


def test_running_month_report_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path), budget=BUDGET), TODAY)
    items = dict(r.items)
    # December to the 16th: 13,500 + 5,500 + 9,000 + 1,250.50 = 29,250.50. November to the 16th (fair compare):
    # 12,000 + 5,000 + 8,500 = 25,500 -> up 3,750.50 / 25,500 = 14.7%
    assert items["Spent in Dec-2026 (to 16-Dec-2026)"] == "Rs 29,250.50"
    assert items["Nov-2026 to day 16"] == "Rs 25,500 (up 14.7%)"
    assert items["Average a day"] == "Rs 1,828.16"  # 29,250.50 / 16 = 1,828.156
    # 60,000 - 29,250.50 = 30,749.50 left for 16 days (16 to 31 Dec) = 1,921.84 a day
    assert items["Budget"] == "Rs 60,000: Rs 30,749.50 left"
    assert items["Can spend a day for the rest of the month"] == "Rs 1,921.84 for 16 day(s)"
    assert items["Paid by"] == "Cash Rs 14,750.50, Bank transfer Rs 9,000, JazzCash / Easypaisa Rs 5,500"
    assert r.rows[0] == ["Groceries", "Rs 13,500", "46.2%", "Rs 12,000", "+Rs 1,500", "Rs 25,000", "Rs 11,500 left"]
    assert [row[0] for row in r.rows] == ["Groceries", "Bills", "Petrol", "Medicine", "Eating out"]
    assert r.rows[3][1:5] == ["Rs 1,250.50", "4.3%", "Rs 0", "+Rs 1,250.50"]
    assert r.rows[4] == ["Eating out", "Rs 0", "0.0%", "Rs 0", "same", "Rs 4,000", "Rs 4,000 left"]


def test_past_month_year_and_find(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, month="november 2026"), TODAY)
    items = dict(r.items)
    # all of November 34,500 against all of October 10,000: up 245.0%; 34,500 / 30 days = 1,150
    assert items["Spent in Nov-2026"] == "Rs 34,500" and items["Oct-2026"] == "Rs 10,000 (up 245.0%)"
    assert items["Average a day"] == "Rs 1,150"
    y = core.run(form(p, action=core.YEAR), TODAY)
    items = dict(y.items)
    # Oct + Nov + Dec = 73,750.50 over 3 months = 24,583.50
    assert items["Spent in 2026"] == "Rs 73,750.50"
    assert items["Monthly average"] == "Rs 24,583.50 over 3 month(s)"
    assert items["Biggest month"] == "Nov-2026 (Rs 34,500)"
    assert items["Top categories"] == "Groceries Rs 41,500 (56.3%), Bills Rs 17,500 (23.7%), Petrol Rs 10,500 (14.2%)"
    assert [row[0] for row in y.rows] == ["Oct-2026", "Nov-2026", "Dec-2026"]
    f = core.run(form(p, action=core.FIND, find="k-electric"), TODAY)
    assert dict(f.items)["Total"] == "Rs 17,500" and [row[5] for row in f.rows] == [5, 10]


def test_adding_keeps_the_category_spelling(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.ADD, category="  GROCERIES ", amount="Rs 2,000", paid_by="Card",
                      date="16-12-2026"), TODAY)
    assert r.items[0] == ("Done", "Row 12: Rs 2,000 on Groceries, 16-Dec-2026, Card.")
    assert dict(r.items)["Spent in Dec-2026 (to 16-Dec-2026)"] == "Rs 31,250.50"
    assert p.read_text(encoding="utf-8").endswith("16-Dec-2026,Groceries,2000,Card,\n")
    new = tmp_path / "new.csv"
    r = core.run(form(new, action=core.ADD, category="Rent", amount="45000", date="01-12-2026"), TODAY)
    assert dict(r.items)["Spent in Dec-2026 (to 16-Dec-2026)"] == "Rs 45,000"


def test_bad_input_is_refused_and_nothing_is_written(tmp_path):
    p = book(tmp_path)
    before = p.read_bytes()
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.ADD, category="Petrol", amount="five hundred"), TODAY)
    with pytest.raises(InputError, match="Petrol is already in the book"):
        core.run(form(p, action=core.ADD, category="Petrl", amount="500"), TODAY)
    with pytest.raises(InputError, match="greater than 0"):
        core.run(form(p, action=core.ADD, category="Petrol", amount="0"), TODAY)
    with pytest.raises(InputError, match="future"):
        core.run(form(p, action=core.ADD, category="Petrol", amount="500", date="17-12-2026"), TODAY)
    with pytest.raises(InputError, match="should be one of"):
        core.run(form(p, action=core.ADD, category="Petrol", amount="500", paid_by="cheque"), TODAY)
    with pytest.raises(InputError, match="should look like Food = 25000"):
        core.run(form(p, budget="Groceries 25000"), TODAY)
    with pytest.raises(InputError, match="more than the total budget"):
        core.run(form(p, budget="Total = 10000\nGroceries = 25000"), TODAY)
    with pytest.raises(InputError, match="not a month"):
        core.run(form(p, month="Smarch-2026"), TODAY)
    with pytest.raises(InputError, match="has not started yet"):
        core.run(form(p, month="Jan-2027"), TODAY)
    with pytest.raises(InputError, match="no expenses in 2025"):
        core.run(form(p, action=core.YEAR, month="Jan-2025"), TODAY)
    assert p.read_bytes() == before
    with pytest.raises(InputError, match="Row 3 of the book: Amount must be at least 0"):
        core.run(form(book(tmp_path, "Date,Category,Amount,Paid by,Note\n01-12-2026,Food,100,Cash,\n"
                                     "02-12-2026,Food,-50,Cash,\n")), TODAY)


def test_spec_matches_inputs():
    assert {i.id for i in app.SPEC["inputs"]} == {"book", "action", "category", "amount", "paid_by", "date", "note",
                                                  "month", "budget", "find"}
    assert app.SPEC["tagline"] == "Personal expenses with reports"
