from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)


def form(path, **kw):
    v = {"book": str(path), "action": core.DUE, "tenant": "", "place": "", "amount": "", "receipt": "", "date": "",
         "note": "", "landlord": ""}
    v.update(kw)
    return v


def rent_book(tmp_path):
    p = tmp_path / "rent book.csv"
    for kw in (dict(action=core.ADD_TENANT, tenant="Imran Ali", place="Flat B-2", amount="25,000", date="31-08-2026"),
               dict(action=core.ADD_DEPOSIT, tenant="Imran Ali", amount="50000", date="31-08-2026"),
               dict(action=core.RECEIVE, tenant="imran ali", amount="75000", date="05-10-2026"),
               dict(action=core.NEW_RENT, tenant="Imran Ali", amount="27500", date="01-11-2026"),
               dict(action=core.ADD_TENANT, tenant="Shazia", place="Shop 3", amount="15000", date="10-12-2026"),
               dict(action=core.ADD_CHARGE, tenant="Shazia", amount="2000", date="12-12-2026", note="electricity")):
        core.run(form(p, **kw), TODAY)
    return p


def test_rent_falls_due_each_month_worked_by_hand(tmp_path):
    p = rent_book(tmp_path)
    r = core.run(form(p), TODAY)
    items = dict(r.items)
    # Imran moved in 31 Aug: rent due 31 Aug, 30 Sep (short month), 31 Oct, 30 Nov; 31 Dec has not come.
    # 25000 x 3 + 27500 (the new rent from 1 Nov) = 102500, paid 75000 -> 27500 due (Nov).
    # Shazia: rent of 10 Dec 15000 + charge 2000 = 17000 due.
    assert items["Total due"] == "Rs 44,500" and items["Tenants who owe"] == "2 of 2"
    assert items["Monthly rent of current tenants"] == "Rs 42,500"
    assert items["Security deposits held"] == "Rs 50,000" and items["Received in Dec-2026"] == "Rs 0"
    assert r.rows[0] == ["Imran Ali", "Flat B-2", "Rs 27,500", "01-Nov-2026", "Rs 27,500 due", "Nov-2026",
                         "05-Oct-2026", "31-Dec-2026"]
    assert r.rows[1][4:6] == ["Rs 17,000 due", "Dec-2026"]
    assert core.nth_due(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert core.nth_due(date(2028, 1, 31), 1) == date(2028, 2, 29)


def test_receipt_and_statement(tmp_path):
    p = rent_book(tmp_path)
    r = core.run(form(p, action=core.RECEIVE, tenant="Imran Ali", amount="30000", landlord="Malik Properties"), TODAY)
    items = dict(r.items)
    assert items["Done"] == "Row 8: payment of Rs 30,000 from Imran Ali, receipt 2"
    assert items["Imran Ali"] == "Rs 2,500 advance"
    lines = r.text.splitlines()
    assert lines[:2] == ["MALIK PROPERTIES", "RENT RECEIPT No. 2"]
    assert "In words: Thirty Thousand Rupees only" in lines and "Balance before: Rs 27,500 due" in lines
    assert [row[1] for row in r.rows][:3] == ["Moved in, rent Rs 25,000", "Rent for Aug-2026",
                                              "Security deposit Rs 50,000 (kept apart)"]
    assert r.rows[4] == ["05-Oct-2026", "Payment, receipt 1", "", "Rs 75,000", "Rs 25,000 advance", ""]
    assert items["Next rent due"] == "31-Dec-2026: Rs 27,500"


def test_moving_out_settles_against_the_deposit(tmp_path):
    p = rent_book(tmp_path)
    r = core.run(form(p, action=core.LEAVE, tenant="Imran Ali", date="15-12-2026"), TODAY)
    # dues 27500 - deposit 50000 -> the landlord returns 22500
    assert dict(r.items)["After the deposit"] == "return Rs 22,500 to the tenant"
    d = core.run(form(p), TODAY)
    assert d.rows[1][0] == "Imran Ali" and d.rows[1][7] == "moved out 15-Dec-2026"
    assert dict(d.items)["Security deposits held"] == "Rs 0"
    # the flat is free again for a new tenant
    core.run(form(p, action=core.ADD_TENANT, tenant="Nadia", place="flat b-2", amount="28000", date="16-12-2026"),
             TODAY)
    assert dict(core.run(form(p), TODAY).items)["Total due"] == "Rs 72,500"  # 27500 + 17000 + 28000


def test_bad_input_is_refused_and_nothing_is_written(tmp_path):
    p = rent_book(tmp_path)
    before = p.read_bytes()
    with pytest.raises(InputError, match="Shop 3 is still let to Shazia"):
        core.run(form(p, action=core.ADD_TENANT, tenant="Kamran", place="shop 3", amount="1000"), TODAY)
    with pytest.raises(InputError, match="already in the book"):
        core.run(form(p, action=core.ADD_TENANT, tenant="SHAZIA", place="Shop 4", amount="1000"), TODAY)
    with pytest.raises(InputError, match="Did you mean Imran Ali"):
        core.run(form(p, action=core.RECEIVE, tenant="Imran Aly", amount="100"), TODAY)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.RECEIVE, tenant="Shazia", amount="15k"), TODAY)
    with pytest.raises(InputError, match="at most Rs 10,000,000"):
        core.run(form(p, action=core.RECEIVE, tenant="Shazia", amount="20000000"), TODAY)
    with pytest.raises(InputError, match="already Rs 27,500"):
        core.run(form(p, action=core.NEW_RENT, tenant="Imran Ali", amount="27500"), TODAY)
    with pytest.raises(InputError, match="moved in on 10-Dec-2026"):
        core.run(form(p, action=core.RECEIVE, tenant="Shazia", amount="100", date="01-12-2026"), TODAY)
    with pytest.raises(InputError, match="future"):
        core.run(form(p, action=core.RECEIVE, tenant="Shazia", amount="100", date="20-12-2026"), TODAY)
    with pytest.raises(InputError, match="Enter the property"):
        core.run(form(p, action=core.ADD_TENANT, tenant="Kamran", amount="1000"), TODAY)
    assert p.read_bytes() == before


def test_book_edited_in_excel_is_checked(tmp_path):
    p = tmp_path / "rent.csv"
    head = "Date,Tenant,Property,Entry,Amount,Receipt,Note\n"
    p.write_text(head + "01-12-2026,Ali,Shop 1,Payment received,500,1,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of the book: Ali has no \"Moved in\" row"):
        core.run(form(p), TODAY)
    p.write_text(head + "01-11-2026,Ali,Shop 1,moved in,500,,\n02-11-2026,Ali,Shop 1,paid,500,7,\n"
                 "03-11-2026,Ali,Shop 1,paid,500,7,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 4 of the book: receipt 7 is already used in row 3"):
        core.run(form(p), TODAY)
    ids = {i.id for i in app.SPEC["inputs"]}
    assert ids == {"book", "action", "tenant", "place", "amount", "receipt", "date", "note", "landlord"}
