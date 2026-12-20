from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
BOOK = """Date,Description,Cash in,Cash out
01-12-2026,Cash in hand,5000,
01-12-2026,Sales,"12,500",
01-12-2026,Electricity bill,,3200
02-12-2026,Sales,9000,
02-12-2026,Salary Ahmed,,15000
02-12-2026,Tea,,250
03-12-2026,Paid to Ali Traders,,10000
"""


def book(tmp_path, body=BOOK):
    p = tmp_path / "cash.csv"
    p.write_text(body, encoding="utf-8", newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "kind": core.IN, "amount": "", "description": "", "date": "",
         "start": "", "end": "", "view": "Daily summary", "counted": ""}
    v.update(kw)
    return v


def test_daily_summary_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    # 1 Dec: 0 + 17,500 - 3,200 = 14,300; 2 Dec: 14,300 + 9,000 - 15,250 = 8,050; 3 Dec: 8,050 - 10,000 = -1,950
    assert r.rows == [["01-Dec-2026", "Rs 0", "Rs 17,500", "Rs 3,200", "Rs 14,300"],
                      ["02-Dec-2026", "Rs 14,300", "Rs 9,000", "Rs 15,250", "Rs 8,050"],
                      ["03-Dec-2026", "Rs 8,050", "Rs 0", "Rs 10,000", "-Rs 1,950"]]
    items = dict(r.items)
    assert items["Cash in"] == "Rs 26,500" and items["Cash out"] == "Rs 28,450"
    assert items["Cash in hand (closing)"] == "-Rs 1,950"
    assert "below zero at the end of 1 day(s), first on 03-Dec-2026" in r.note


def test_one_day_opens_with_earlier_cash_and_checks_the_drawer(tmp_path):
    r = core.run(form(book(tmp_path), start="2-12-2026", end="2-12-2026", counted="8,000", view="Every entry"), TODAY)
    items = dict(r.items)
    assert items["Opening cash"] == "Rs 14,300"
    assert items["Cash in hand (closing)"] == "Rs 8,050"
    assert items["Difference"] == "Rs 50 short"
    assert [row[4] for row in r.rows] == ["Rs 23,300", "Rs 8,300", "Rs 8,050"]
    assert r.note == ""
    r = core.run(form(book(tmp_path), end="1-12-2026", counted="14400"), TODAY)
    assert dict(r.items)["Difference"] == "Rs 100 excess"


def test_add_entries(tmp_path):
    p = tmp_path / "new cash.csv"
    core.run(form(p, action=core.ADD, amount="2000", description="Cash in hand", date="15-12-2026"), TODAY)
    r = core.run(form(p, action=core.ADD, kind=core.OUT, amount="499.50", description="Stationery",
                      date="16-12-2026", counted="1500.50"), TODAY)
    assert dict(r.items)["Cash in hand (closing)"] == "Rs 1,500.50"
    assert dict(r.items)["Difference"] == "matches the book"
    assert "Added to row 3: 16-Dec-2026, Stationery, Cash out Rs 499.50" in r.note
    assert p.read_text(encoding="utf-8-sig").splitlines() == [
        "Date,Description,Cash in,Cash out", "15-Dec-2026,Cash in hand,2000,", "16-Dec-2026,Stationery,,499.50"]


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.ADD, amount="1O0", description="x"), TODAY)
    with pytest.raises(InputError, match="description"):
        core.run(form(p, action=core.ADD, amount="100"), TODAY)
    with pytest.raises(InputError, match="Cash counted"):
        core.run(form(p, counted="-5"), TODAY)
    with pytest.raises(InputError, match="no entries in the chosen dates"):
        core.run(form(p, start="1-1-2027"), TODAY)
    with pytest.raises(InputError, match="Row 3 of the book: put the amount in either"):
        core.run(form(book(tmp_path, BOOK.replace('"12,500",', '"12,500",50'))), TODAY)
    with pytest.raises(InputError, match="Row 4 of the book: put the amount in either"):
        core.run(form(book(tmp_path, BOOK.replace(",,3200", ",,"))), TODAY)


def test_spec_inputs():
    assert [i.id for i in app.SPEC["inputs"]][:4] == ["book", "action", "kind", "amount"]
