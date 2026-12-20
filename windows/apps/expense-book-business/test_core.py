from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
BOOK = """Date,Category,Amount,Paid from,Note
03-10-2026,Rent,40000,Bank,
05-10-2026,Electricity,8750,Cash,
15-10-2026,Salaries,60000,Bank,
02-11-2026,Rent,40000,bank,
07-11-2026,electricity ,9250,Cash,
20-11-2026,Transport,3500,JazzCash,
30-11-2026,Salaries,60000,Bank,
05-12-2026,Rent,40000,Bank,
"""


def book(tmp_path, body=BOOK):
    p = tmp_path / "expenses.csv"
    p.write_text(body, encoding="utf-8", newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "category": "", "amount": "", "paid": "Cash", "date": "",
         "note": "", "start": "", "end": "", "group": "Category"}
    v.update(kw)
    return v


def test_by_category_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    items = dict(r.items)
    # Oct 108,750 + Nov 112,750 + Dec 40,000 = 261,500 over 3 months -> 87,166.67
    assert items["Total expenses"] == "Rs 261,500"
    assert items["Average per month"] == "Rs 87,166.67"
    assert items["Months covered"] == "3 (Oct 2026 to Dec 2026)"
    # Rent and Salaries are 120,000 each: 120,000 / 261,500 = 45.89% -> 45.9%
    assert items["Biggest category"] == "Rent and Salaries: Rs 120,000 (45.9%)"
    assert r.rows == [["Rent", 3, "Rs 120,000", "45.9%"], ["Salaries", 2, "Rs 120,000", "45.9%"],
                      ["Electricity", 2, "Rs 18,000", "6.9%"], ["Transport", 1, "Rs 3,500", "1.3%"]]


def test_other_groupings_and_dates(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, group="Paid from"), TODAY)
    assert [(row[0], row[2]) for row in r.rows] == [("Bank", "Rs 240,000"), ("Cash", "Rs 18,000"),
                                                    ("JazzCash / Easypaisa", "Rs 3,500")]
    r = core.run(form(p, group="Month", start="1-11-2026", end="30-11-2026"), TODAY)
    assert r.rows == [["Nov 2026", 4, "Rs 112,750", "100.0%"]]
    assert dict(r.items)["Average per month"] == "Rs 112,750"
    r = core.run(form(p, group="Category by month", end="31-10-2026"), TODAY)
    assert r.rows == [["Oct 2026", "Salaries", 1, "Rs 60,000"], ["Oct 2026", "Rent", 1, "Rs 40,000"],
                      ["Oct 2026", "Electricity", 1, "Rs 8,750"]]


def test_add_expense_keeps_the_books_spelling(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.ADD, category="  ELECTRICITY", amount="9,100", date="14-12-2026",
                      start="1-12-2026"), TODAY)
    assert p.read_text(encoding="utf-8").splitlines()[-1] == "14-Dec-2026,Electricity,9100,Cash,"
    assert dict(r.items)["Total expenses"] == "Rs 49,100"
    assert "Added to row 10" in r.note


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="category"):
        core.run(form(p, action=core.ADD, amount="100"), TODAY)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.ADD, category="Tea", amount="100 rupees"), TODAY)
    with pytest.raises(InputError, match="Paid from \"Cheque\""):
        core.run(form(p, action=core.ADD, category="Tea", amount="100", paid="Cheque"), TODAY)
    with pytest.raises(InputError, match="not a date"):
        core.run(form(p, start="2026-13-01"), TODAY)
    with pytest.raises(InputError, match="Row 5 of the book: Amount must be greater than 0"):
        core.run(form(book(tmp_path, BOOK.replace("40000,bank", "0,bank"))), TODAY)
    assert "Tea" not in p.read_text(encoding="utf-8")


def test_spec_inputs():
    assert app.SPEC["inputs"][-1].options == ["Category", "Month", "Paid from", "Category by month"]
