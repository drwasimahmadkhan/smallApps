from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NOW = datetime(2026, 12, 17, 18, 30)
PRICES = "Code,Name,Price\nM01,Milk 1L,200\nB02,Bread,150\nS03,Sugar per kg,160\nE04,Eggs (dozen),330\n"


def setup(tmp_path, prices=PRICES):
    p = tmp_path / "prices.csv"
    p.write_text(prices, encoding="utf-8")
    return p


def form(tmp_path, **kw):
    v = {"products": str(tmp_path / "prices.csv"), "book": str(tmp_path / "sales.csv"), "action": core.PREVIEW,
         "cart": "M01 2\nS03 x 1.5\nbread\nM01", "discount": "5%", "cash": "1000", "round": True, "period": "",
         "bill_no": ""}
    v.update(kw)
    return v


def test_bill_worked_by_hand(tmp_path):
    setup(tmp_path)
    r = core.run(form(tmp_path), NOW)
    items = dict(r.items)
    # milk 2 + 1 = 3 x 200 = 600; sugar 1.5 x 160 = 240; bread 150: subtotal 990.
    # 5% = 49.50 -> 940.50, rounded to 941 (+0.50); cash 1,000 -> change 59
    assert items["Subtotal"] == "Rs 990" and items["Total"] == "Rs 941" and items["Change to give"] == "Rs 59"
    assert items["Items"] == "3"
    text = r.text.splitlines()
    def pair(a, b):  # a line of the 40-character bill: text left, amount right
        return a + b.rjust(40 - len(a))
    assert pair("  3 x Rs 200", "Rs 600") in text and pair("Discount", "-Rs 49.50") in text
    assert pair("Rounding", "Rs 0.50") in text and pair("TOTAL", "Rs 941") in text
    assert not (tmp_path / "sales.csv").exists()


def test_save_summary_and_cancel(tmp_path):
    setup(tmp_path)
    first = core.run(form(tmp_path, action=core.SAVE), NOW)
    assert dict(first.items)["Bill number"] == "1"
    second = core.run(form(tmp_path, action=core.SAVE, cart="E04", discount="", cash=""), datetime(2026, 12, 17, 19, 0))
    assert dict(second.items)["Bill number"] == "2" and dict(second.items)["Total"] == "Rs 330"
    book = (tmp_path / "sales.csv").read_text(encoding="utf-8-sig").splitlines()
    assert book[0] == "Date,Time,Bill,Code,Item,Qty,Rate,Amount"
    assert book[1] == "17-12-2026,18:30,1,M01,Milk 1L,3,200,600"
    assert book[4] == "17-12-2026,18:30,1,DISCOUNT,Discount,1,-49.50,-49.50"
    assert book[5] == "17-12-2026,18:30,1,ROUNDING,Rounding,1,0.50,0.50"
    s = dict(core.run(form(tmp_path, action=core.SUMMARY), NOW).items)
    # 941 + 330 = 1,271 taken; goods 990 + 330 = 1,320; discount 49.50; rounding 0.50
    assert s["Money taken"] == "Rs 1,271" and s["Bills"] == "2" and s["Goods sold"] == "Rs 1,320"
    assert s["Discounts given"] == "Rs 49.50" and s["Rounding"] == "Rs 0.50"
    table = core.run(form(tmp_path, action=core.SUMMARY, period="17-12-2026"), NOW).rows
    assert [row[1] for row in table] == ["Milk 1L", "Eggs (dozen)", "Sugar per kg", "Bread"]
    assert table[0][2:] == ["3", "Rs 600"]
    c = core.run(form(tmp_path, action=core.CANCEL, bill_no="2"), NOW)
    assert dict(c.items)["Money to give back"] == "Rs 330"
    s = dict(core.run(form(tmp_path, action=core.SUMMARY, period="16-12-2026 to 17-12-2026"), NOW).items)
    assert s["Money taken"] == "Rs 941" and s["Bills"] == "1" and s["Cancelled bills"] == "1"
    with pytest.raises(InputError, match="already cancelled"):
        core.run(form(tmp_path, action=core.CANCEL, bill_no="2"), NOW)
    third = core.run(form(tmp_path, action=core.SAVE, cart="B02 2", discount="", cash=""), NOW)
    assert dict(third.items)["Bill number"] == "3"
    assert "Cancel bill 2?" in app.confirm({"action": core.CANCEL, "bill_no": "2"})


def test_xlsx_price_list_and_names(tmp_path):
    import zipfile
    x = tmp_path / "prices.xlsx"
    with zipfile.ZipFile(x, "w") as z:
        ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" ' \
             'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
        z.writestr("xl/workbook.xml", f'<workbook {ns}><sheets><sheet name="S" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                   'relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="x"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {ns}><sheetData>'
                   '<row r="1"><c r="A1" t="inlineStr"><is><t>Code</t></is></c><c r="B1" t="inlineStr"><is><t>Item</t></is></c>'
                   '<c r="C1" t="inlineStr"><is><t>Rate</t></is></c></row>'
                   '<row r="2"><c r="A2"><v>101</v></c><c r="B2" t="inlineStr"><is><t>Rice 5kg</t></is></c><c r="C2"><v>2450</v></c></row>'
                   '</sheetData></worksheet>')
    r = core.run(form(tmp_path, products=str(x), cart="rice 5kg, 2", discount="", cash="", round=False), NOW)
    assert dict(r.items)["Total"] == "Rs 4,900"
    (tmp_path / "p2.csv").write_text("Code,Name,Price\nBOX2,Tissue box,90\nP5,Pepsi 500,60\n", encoding="utf-8")
    r = core.run(form(tmp_path, products=str(tmp_path / "p2.csv"), cart="box2\nPepsi 500\nBOX2 x 2", discount="",
                      cash="", round=False), NOW)
    # a code ending in X2 and a name ending in 500 are products, not quantities: 3 boxes x 90 + 60 = 330
    assert dict(r.items)["Total"] == "Rs 330" and dict(r.items)["Items"] == "2"


def test_bad_input_refused(tmp_path):
    setup(tmp_path)
    with pytest.raises(InputError, match="Did you mean M01"):
        core.run(form(tmp_path, cart="M10 1"), NOW)
    with pytest.raises(InputError, match="cannot be 0|at least"):
        core.run(form(tmp_path, cart="M01 0"), NOW)
    with pytest.raises(InputError, match="less than the total"):
        core.run(form(tmp_path, cash="500"), NOW)
    with pytest.raises(InputError, match="more than the bill"):
        core.run(form(tmp_path, cart="B02", discount="200"), NOW)
    with pytest.raises(InputError, match="no sales book"):
        core.run(form(tmp_path, action=core.SUMMARY), NOW)
    with pytest.raises(InputError, match="not a date"):
        (tmp_path / "sales.csv").write_text("Date,Time,Bill,Code,Item,Qty,Rate,Amount\n", encoding="utf-8")
        core.run(form(tmp_path, action=core.SUMMARY, period="yesterday"), NOW)
    setup(tmp_path, "Code,Name,Price\nM01,Milk,200\nm01,Milk big,300\n")
    with pytest.raises(InputError, match="twice"):
        core.run(form(tmp_path), NOW)
    setup(tmp_path, "Code,Title\nM01,Milk\n")
    with pytest.raises(InputError, match="Code, Name and Price"):
        core.run(form(tmp_path), NOW)
    setup(tmp_path, "Code,Name,Price\nM01,Milk,two hundred\n")
    with pytest.raises(InputError, match="Row 2 of the price list"):
        core.run(form(tmp_path), NOW)


def test_book_errors_named_and_sale_rolled_back(tmp_path, monkeypatch):
    setup(tmp_path)
    book = tmp_path / "sales.csv"
    book.write_text("Date,Time,Bill,Code,Item,Qty,Rate,Amount\n17-12-2026,10:00,1,M01,Milk,1,200,abc\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of the sales book"):
        core.run(form(tmp_path, action=core.SAVE), NOW)
    book.write_text("Date,Time,Bill,Code,Item,Qty,Rate,Amount\n17-12-2026,10:00,1,M01,Milk,1,200,200\n", encoding="utf-8")
    before = book.read_bytes()
    real = core.load_book
    calls = []

    def fails_after_write(p):
        calls.append(p)
        if len(calls) > 1:
            raise InputError("Row 3 of the sales book: something odd")
        return real(p)
    monkeypatch.setattr(core, "load_book", fails_after_write)
    with pytest.raises(InputError, match="was not saved"):
        core.run(form(tmp_path, action=core.SAVE), NOW)
    assert book.read_bytes() == before
