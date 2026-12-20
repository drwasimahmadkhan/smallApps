from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
BOOK = """Date,Item,Entry,Qty,Rate,Note
01-12-2026,Basmati rice (kg),Opening stock,100,300,
05-12-2026,Basmati rice (kg),Purchase,50,330,
08-12-2026,Basmati rice (kg),Sale,60,380,
10-12-2026,Basmati rice (kg),Purchase,60,340,
12-12-2026,Basmati rice (kg),Stock out (damaged or used),2,,wet bag
14-12-2026,basmati rice (KG),sale,48,390,
01-12-2026,Cooking oil (litre),Purchase,12,540,
03-12-2026,Cooking oil (litre),Purchase,12,545,
09-12-2026,Cooking oil (litre),Sale,5,600,
"""


def book(tmp_path, body=BOOK, name="stock.csv"):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8", newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "item": "", "kind": core.PURCHASE, "qty": "", "rate": "",
         "date": "", "note": "", "start": "", "end": ""}
    v.update(kw)
    return v


def test_moving_average_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    # Rice: 100 @ 300 + 50 @ 330 = 46,500 / 150 = 310; sell 60 -> cost 18,600, 90 left = 27,900;
    # + 60 @ 340 = 48,300 / 150 = 322; 2 damaged = 644; sell 48 -> cost 15,456; 100 left x 322 = 32,200.
    assert r.rows[0] == ["Basmati rice (kg)", "100", "Rs 322", "Rs 32,200", "108", "Rs 41,520", "Rs 34,056",
                         "Rs 7,464"]
    # Oil: (6,480 + 6,540) / 24 = 542.50; sell 5 -> cost 2,712.50; 19 left = 10,307.50
    assert r.rows[1] == ["Cooking oil (litre)", "19", "Rs 542.50", "Rs 10,307.50", "5", "Rs 3,000", "Rs 2,712.50",
                         "Rs 287.50"]
    items = dict(r.items)
    assert items["Stock value now"] == "Rs 42,507.50"
    assert items["Cost of sales (average cost)"] == "Rs 36,768.50"
    # profit 44,520 - 36,768.50 = 7,751.50 = 17.41...% of sales
    assert items["Gross profit"] == "Rs 7,751.50 (17.4% of sales)"
    assert items["Written off (damaged or used)"] == "Rs 644"


def test_value_on_an_earlier_date_and_item_movements(tmp_path):
    r = core.run(form(book(tmp_path), end="9-12-2026"), TODAY)
    assert dict(r.items)["Stock value on 09-Dec-2026"] == "Rs 38,207.50"  # 27,900 + 10,307.50
    r = core.run(form(book(tmp_path), item="basmati rice (kg)"), TODAY)
    assert [row[6] for row in r.rows] == ["Rs 300", "Rs 310", "Rs 310", "Rs 322", "Rs 322", "Rs 322"]
    assert r.rows[2][4] == "Rs 18,600"
    r = core.run(form(book(tmp_path), start="10-12-2026"), TODAY)
    assert dict(r.items)["Sales"] == "Rs 18,720"  # only the 14 Dec sale: 48 x 390


def test_add_entries_and_refuse_overselling(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.ADD, item="Cooking oil (litre)", qty="1", rate="550", date="15-12-2026"), TODAY)
    # 10,307.50 + 550 = 10,857.50 over 20 litres = 542.875 -> 542.88
    assert dict(r.items)["Average cost"] == "Rs 542.88"
    assert p.read_text(encoding="utf-8").splitlines()[-1] == "15-Dec-2026,Cooking oil (litre),Purchase,1,550,"
    before = p.read_bytes()
    with pytest.raises(InputError, match="not added.*Row 12 of the book: 16-Dec-2026 takes out 21 of Cooking oil "
                                         ".* only 20 are in stock"):
        core.run(form(p, action=core.ADD, item="Cooking oil (litre)", kind=core.SALE, qty="21", rate="600",
                      date="16-12-2026"), TODAY)
    assert p.read_bytes() == before
    # A back-dated sale that fits on its own day but leaves too little for the 9 Dec sale is taken back too:
    # 24 litres on 4 Dec - 20 = 4, then 9 Dec sells 5.
    with pytest.raises(InputError, match="not added.*Row 10 of the book: 09-Dec-2026 takes out 5 .* only 4"):
        core.run(form(p, action=core.ADD, item="Cooking oil (litre)", kind=core.SALE, qty="20", rate="600",
                      date="4-12-2026"), TODAY)
    assert p.read_bytes() == before


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="valid number for Qty"):
        core.run(form(p, action=core.ADD, item="Salt", qty="ten", rate="5"), TODAY)
    with pytest.raises(InputError, match="Enter the sale price"):
        core.run(form(p, action=core.ADD, item="Basmati rice (kg)", kind=core.SALE, qty="1"), TODAY)
    with pytest.raises(InputError, match="at most 3 decimals"):
        core.run(form(p, action=core.ADD, item="Salt", qty="1.2345", rate="5"), TODAY)
    with pytest.raises(InputError, match="Row 4 of the book: 08-Dec-2026 takes out 160"):
        core.run(form(book(tmp_path, BOOK.replace("Sale,60,380", "Sale,160,380"), "bad.csv")), TODAY)
    with pytest.raises(InputError, match="no item called \"Sugar\""):
        core.run(form(p, item="Sugar"), TODAY)


def test_spec_inputs():
    assert app.SPEC["inputs"][3].options == [core.PURCHASE, core.SALE, core.OPENING, core.STOCK_OUT]


def test_first_entry_cannot_be_a_sale(tmp_path):
    new = tmp_path / "new stock.csv"
    with pytest.raises(InputError, match="not added.*only 0 are in stock"):
        core.run(form(new, action=core.ADD, item="Ghee", kind=core.SALE, qty="1", rate="500", date="1-12-2026"), TODAY)
    assert not new.exists()  # the new book is taken away again, not left with a wrong row
