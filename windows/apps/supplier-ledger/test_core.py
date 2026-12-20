from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
BOOK = """Date,Supplier,Entry,Amount,Bill no,Note
01-11-2026,Al-Madina Traders,Purchase on credit,"50,000",101,
10-11-2026,Al-Madina Traders,purchase,30000,115,
15-11-2026,al-madina traders,Purchase return,5000,101,2 cartons damaged
20-11-2026,Al-Madina Traders,Payment made,40000,,cheque 4411
25-11-2026,Al-Madina Traders,Cash purchase (paid now),8000,130,
05-12-2026,Fresh Dairy,Purchase on credit,12000,D-9,
12-12-2026,Fresh Dairy,Payment made,15000,,
"""


def book(tmp_path, body=BOOK):
    p = tmp_path / "suppliers.csv"
    p.write_text(body, encoding="utf-8", newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "supplier": "", "kind": core.CREDIT, "amount": "", "bill": "",
         "date": "", "note": ""}
    v.update(kw)
    return v


def test_all_suppliers_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    items = dict(r.items)
    # Al-Madina: bought 50,000 + 30,000 + 8,000 cash = 88,000; returned 5,000; paid 40,000 + 8,000 = 48,000
    # -> 88,000 - 5,000 - 48,000 = 35,000 to pay. Fresh Dairy: 12,000 - 15,000 = 3,000 advance.
    assert items["Total to pay suppliers"] == "Rs 35,000"
    assert items["Suppliers you owe"] == "1 of 2"
    assert items["Advances with suppliers"] == "Rs 3,000"
    assert items["All purchases in the book"] == "Rs 100,000"
    # Return (5,000) then payment (40,000) clear bill 101 first: 5,000 of it is still unpaid since 1 Nov = 45 days.
    assert r.rows[0] == ["Al-Madina Traders", "Rs 88,000", "Rs 5,000", "Rs 48,000", "Rs 35,000 to pay",
                         "01-Nov-2026", 45, "25-Nov-2026"]
    assert r.rows[1][4] == "Rs 3,000 advance"


def test_statement_running_balance(tmp_path):
    r = core.run(form(book(tmp_path), supplier="AL-MADINA TRADERS"), TODAY)
    assert [row[7] for row in r.rows] == ["Rs 50,000 to pay", "Rs 80,000 to pay", "Rs 75,000 to pay",
                                          "Rs 35,000 to pay", "Rs 35,000 to pay"]
    # the cash purchase shows in both the purchase and the paid column
    assert r.rows[4][4:7] == ["Rs 8,000", "Rs 8,000", ""]
    assert dict(r.items)["Returns"] == "Rs 5,000"


def test_add_entries(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.ADD, supplier="Fresh Dairy", amount="4,500", bill="D-14", date="16/12/2026"),
                 TODAY)
    # 3,000 advance is used up by the new 4,500 bill: 1,500 to pay, unpaid since today.
    assert r.items[0] == ("Fresh Dairy", "Rs 1,500 to pay")
    assert dict(r.items)["Unpaid since"] == "16-Dec-2026 (0 days)"
    assert p.read_text(encoding="utf-8").splitlines()[-1] == "16-Dec-2026,Fresh Dairy,Purchase on credit,4500,D-14,"
    new = tmp_path / "new.csv"
    core.run(form(new, action=core.ADD, supplier="Ravi Paper", kind=core.CASH, amount="999.995", date="1-12-2026"),
             TODAY)
    # 999.995 rounds half up to 1,000.00
    r = core.run(form(new, supplier="ravi paper"), TODAY)
    assert r.items[0] == ("Ravi Paper", "Settled")
    assert dict(r.items)["Purchases"] == "Rs 1,000"


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.ADD, supplier="X", amount="5k"), TODAY)
    with pytest.raises(InputError, match="greater than 0"):
        core.run(form(p, action=core.ADD, supplier="X", amount="0"), TODAY)
    with pytest.raises(InputError, match="supplier name"):
        core.run(form(p, action=core.ADD, amount="10"), TODAY)
    with pytest.raises(InputError, match="should be one of"):
        core.run(form(p, action=core.ADD, supplier="X", amount="10", kind="Gift"), TODAY)
    with pytest.raises(InputError, match="Did you mean Fresh Dairy"):
        core.run(form(p, supplier="Fresh Diary"), TODAY)
    with pytest.raises(InputError, match="Row 3 of the book: Date"):
        core.run(form(book(tmp_path, BOOK.replace("10-11-2026", "10-13-2026x"))), TODAY)
    assert "Gift" not in p.read_text(encoding="utf-8")


def test_spec_inputs():
    assert [i.id for i in app.SPEC["inputs"]] == ["book", "action", "supplier", "kind", "amount", "bill", "date", "note"]
