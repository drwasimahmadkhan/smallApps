from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
T1 = datetime(2026, 12, 17, 19, 40)
T2 = datetime(2026, 12, 17, 20, 5)
T3 = datetime(2026, 12, 17, 21, 10)
MENU = ("Code,Item,Price,Station\nK01,Chicken karahi (half),1450,Kitchen\nT01,Chicken tikka,520,Tandoor\n"
        "T02,Naan,40,Tandoor\nD01,Soft drink 1.5L,250,Drinks\n")


def form(tmp_path, **kw):
    (tmp_path / "menu.csv").write_text(MENU, encoding="utf-8")
    v = {"menu": str(tmp_path / "menu.csv"), "book": str(tmp_path / "orders.csv"), "action": core.SEND,
         "table": "5", "items": "", "discount": "", "service": "0", "tax": "0", "payment": "Cash", "cash": "",
         "round": True, "day": ""}
    v.update(kw)
    return v


def pair(a, b):  # a line of the 40-character bill: text left, amount right
    return a + b.rjust(40 - len(a))


def test_table_order_slips_and_bill_worked_by_hand(tmp_path):
    r = core.run(form(tmp_path, items="K01 1\nnaan 4\nD01"), T1)
    assert dict(r.items)["Kitchen slip"] == "KOT 1" and dict(r.items)["Order"] == "1"
    slip = r.text.splitlines()
    assert slip[0] == "KOT 1   Table 5   Order 1"
    # grouped by station, in the order first seen
    assert slip.index("[KITCHEN]") < slip.index("[TANDOOR]") < slip.index("[DRINKS]")
    assert "4 x Naan" in slip and "1 x Chicken karahi (half)" in slip

    # 'Table 5' is the same table; two tikka with a note; one naan taken back
    r = core.run(form(tmp_path, table="Table 5", items="T01 2 (no onion)\nT02 -1"), T2)
    slip = r.text.splitlines()
    assert slip[0] == "KOT 2   Table 5   Order 1" and "   * no onion" in slip and "CANCEL 1 x Naan" in slip
    # food: karahi 1,450 + naan 3 x 40 = 120 + drink 250 + tikka 2 x 520 = 1,040 -> 2,860
    assert dict(r.items)["Food on the table so far"] == "Rs 2,860"

    # bill: 10% off 286 -> 2,574; service 5% = 128.70; tax 16% of 2,702.70 = 432.43 (432.432)
    # exact 3,135.13 -> 3,135 (rounding -0.13); cash 3,200 -> change 65
    v = form(tmp_path, action=core.BILL, discount="10%", service="5", tax="16%", cash="3200")
    r = core.run(v, T3)
    lines = r.text.splitlines()
    assert pair("Food", "Rs 2,860") in lines and pair("Discount", "-Rs 286") in lines
    assert pair("Service charge 5%", "Rs 128.70") in lines and pair("Sales tax 16%", "Rs 432.43") in lines
    assert pair("Rounding", "-Rs 0.13") in lines and pair("TOTAL", "Rs 3,135") in lines
    assert pair("  3 x Rs 40", "Rs 120") in lines and dict(r.items)["Change to give"] == "Rs 65"
    size = (tmp_path / "orders.csv").stat().st_size
    assert size == (tmp_path / "orders.csv").stat().st_size  # showing the bill saves nothing

    r = core.run(dict(v, action=core.CLOSE), T3)
    assert dict(r.items)["Paid"] == "Rs 3,135" and "PAID - thank you" in r.text
    entries = core.load_book(Path(v["book"]))
    # the Amount column of the closed order adds up to what was paid
    assert sum(e["amount"] for e in entries if e["order"] == 1) == 313500
    assert [e["code"] for e in entries][-5:] == ["DISCOUNT", "SERVICE", "TAX", "ROUNDING", "PAID"]
    # the table is free: a new send starts order 2 with slip 3
    r = core.run(form(tmp_path, items="T01"), T3)
    assert dict(r.items)["Order"] == "2" and dict(r.items)["Kitchen slip"] == "KOT 3"


def test_open_tables_and_day_summary(tmp_path):
    core.run(form(tmp_path, items="K01\nT02 2"), T1)                     # table 5: 1,450 + 80 = 1,530
    core.run(form(tmp_path, table="Family 2", items="D01 2"), T1)        # 500
    core.run(form(tmp_path, table="Takeaway 1", items="T01"), T2)        # 520
    r = core.run(form(tmp_path, action=core.OPEN), T3)
    assert dict(r.items)["Open tables"] == "3" and dict(r.items)["Food on open tables"] == "Rs 2,550"
    assert r.rows[0] == ["5", "1", "19:40", "1h 30m", "2", "Rs 1,530"]
    core.run(form(tmp_path, action=core.CLOSE, tax="16"), T3)                           # 1,530 + 244.80 = 1,775
    core.run(form(tmp_path, action=core.CLOSE, table="family 2", payment="Card"), T3)   # 500
    s = core.run(form(tmp_path, action=core.DAY), T3)
    items = dict(s.items)
    # 1,775 + 500 = 2,275: food 2,030, tax 244.80, rounding +0.20
    assert items["Money taken"] == "Rs 2,275" and items["Tables paid"] == "2" and items["Food sold"] == "Rs 2,030"
    assert items["Sales tax collected"] == "Rs 244.80" and items["Rounding"] == "Rs 0.20"
    assert items["Paid by cash"] == "Rs 1,775 (1 table)" and items["Paid by card"] == "Rs 500 (1 table)"
    assert s.rows[0] == ["K01", "Chicken karahi (half)", "1", "Rs 1,450"] and "1 table(s) are still open" in s.note
    assert dict(core.run(form(tmp_path, action=core.DAY, day="16-12-2026"), T3).items)["Tables paid"] == "0"


def test_refusals_leave_the_book_unchanged(tmp_path):
    core.run(form(tmp_path, items="T02 2"), T1)
    book = tmp_path / "orders.csv"
    before = book.read_bytes()
    with pytest.raises(InputError, match="Cannot take back 3 x Naan"):
        core.run(form(tmp_path, items="T02 -3"), T2)
    with pytest.raises(InputError, match="Did you mean T01"):
        core.run(form(tmp_path, items="T001 1"), T2)
    with pytest.raises(InputError, match="no open order to take items back"):
        core.run(form(tmp_path, table="7", items="T02 -1"), T2)
    with pytest.raises(InputError, match="has no open order"):
        core.run(form(tmp_path, table="7", action=core.BILL), T2)
    with pytest.raises(InputError, match="less than the bill"):
        core.run(form(tmp_path, action=core.CLOSE, cash="50"), T2)
    with pytest.raises(InputError, match="only for cash"):
        core.run(form(tmp_path, action=core.CLOSE, cash="100", payment="Card"), T2)
    with pytest.raises(InputError, match="Sales tax %"):
        core.run(form(tmp_path, action=core.BILL, tax="160"), T2)
    with pytest.raises(InputError, match="Enter the table"):
        core.run(form(tmp_path, table="  ", items="T01"), T2)
    with pytest.raises(InputError, match="cannot be 0"):
        core.run(form(tmp_path, items="T01 0"), T2)
    assert book.read_bytes() == before
    with pytest.raises(InputError, match="no orders book"):
        core.run(form(tmp_path, book=str(tmp_path / "other.csv"), action=core.OPEN), T2)
    assert app.confirm(form(tmp_path, action=core.CLOSE)).startswith("Close table 5")
    assert app.confirm(form(tmp_path)) is None


def test_menu_and_book_problems(tmp_path):
    (tmp_path / "bad.csv").write_text("Code,Item,Price\nK01,Karahi,1450\nk01,Again,100\n", encoding="utf-8")
    with pytest.raises(InputError, match="twice"):
        core.run(form(tmp_path, menu=str(tmp_path / "bad.csv"), items="K01"), T1)
    (tmp_path / "bad.csv").write_text("Code,Item,Price\nTAX,Karahi,1450\n", encoding="utf-8")
    with pytest.raises(InputError, match="kept for the app"):
        core.run(form(tmp_path, menu=str(tmp_path / "bad.csv"), items="TAX"), T1)
    # a note with a formula-looking start is kept as text, and read back as typed
    r = core.run(form(tmp_path, items="T01 1 - =extra spicy"), T1)
    assert "   * =extra spicy" in r.text.splitlines()
    assert "'=extra spicy" in (tmp_path / "orders.csv").read_text(encoding="utf-8-sig")
    # a row broken by hand in Excel is named, and nothing is added after it
    book = tmp_path / "orders.csv"
    with open(book, "a", encoding="utf-8") as f:
        f.write("17-12-2026,19:50,5,1,9,T01,Chicken tikka,two,520,1040,\r\n")
    before = book.read_bytes()
    with pytest.raises(InputError, match="Row 3 of the orders book"):
        core.run(form(tmp_path, items="T01"), T2)
    assert book.read_bytes() == before
