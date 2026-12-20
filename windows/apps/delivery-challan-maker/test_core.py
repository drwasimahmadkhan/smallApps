from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)
GOODS = "Cement bag OPC 50 kg | 120 | Bags\nSteel bar 12 mm | 2.5 | tons | Grade 60\nCement bag SRC | 30 | bags\nTiles\t40"


def form(tmp_path, **kw):
    v = {"customer": "Al-Noor Builders", "customer_details": "Plot 21, DHA Phase 6\nLahore", "items": GOODS,
         "challan_no": "", "date": "16-12-2026", "reference": "PO-778", "vehicle": "LES-1234",
         "driver": "Aslam 0300-1234567", "copies": core.COPIES[1], "business": "Rehman Traders",
         "business_details": "Badami Bagh, Lahore", "note": "Unload at gate 2", "register": "",
         "out": str(tmp_path / "challan.pdf")}
    v.update(kw)
    return v


def test_goods_and_unit_totals_by_hand():
    lines = core.items(GOODS)
    assert [x["unit"] for x in lines] == ["Bags", "tons", "bags", "pcs"]   # no unit given = pcs
    assert lines[1]["remarks"] == "Grade 60"
    # 120 bags + 30 bags = 150 Bags (one unit whatever the capitals); tons and pieces stay apart.
    assert core.unit_totals(lines) == [("Bags", Decimal(150)), ("tons", Decimal("2.5")), ("pcs", Decimal(40))]
    assert core.totals_text(lines) == "150 Bags, 2.5 tons, 40 pcs"


def test_pdf_has_two_marked_copies(tmp_path):
    r = core.run(form(tmp_path), TODAY)
    out = tmp_path / "challan.pdf"
    texts = pdf_texts(out)
    assert len(texts) == 2                      # one page per copy
    assert "DELIVERY CHALLAN" in texts[0] and "DC-1" in texts[0]
    assert "Customer copy" in texts[0] and "Office copy" in texts[1]
    assert "Steel bar 12 mm" in texts[1] and "LES-1234" in texts[0] and "PO-778" in texts[0]
    assert "150 Bags, 2.5 tons, 40 pcs" in texts[0]
    items = dict(r.items)
    assert items["Challan"] == "DC-1 for Al-Noor Builders, 16-Dec-2026"
    assert items["Goods"] == "4 lines: 150 Bags, 2.5 tons, 40 pcs"
    assert r.rows[1] == [2, "Steel bar 12 mm", "2.5", "tons", "Grade 60"]
    # Saving again never replaces the first PDF.
    core.run(form(tmp_path, challan_no="DC-2"), TODAY)
    assert (tmp_path / "challan (2).pdf").is_file()


def test_register_gives_next_number_and_refuses_repeats(tmp_path):
    reg = tmp_path / "challans.csv"
    reg.write_text("Challan no,Date,Customer,Items,Total qty,Vehicle,PDF file\n"
                   "DC-0009,10-Dec-2026,Ali,1,5 bags,,a.pdf\n", encoding="utf-8")
    r = core.run(form(tmp_path, register=str(reg), out=""), TODAY)
    assert dict(r.items)["Challan"].startswith("DC-0010 for")
    assert reg.read_text(encoding="utf-8").splitlines()[-1].startswith("DC-0010,16-Dec-2026,Al-Noor Builders,4,")
    assert (tmp_path / "Challan DC-0010 - Al-Noor Builders.pdf").is_file()
    with pytest.raises(InputError, match="already in the register"):
        core.run(form(tmp_path, register=str(reg), challan_no="dc-0010"), TODAY)


def test_many_lines_and_three_copies(tmp_path):
    many = "\n".join(f"Carton of item {i} | {i} | cartons" for i in range(1, 81))
    r = core.run(form(tmp_path, items=many, copies=core.COPIES[2]), TODAY)
    texts = pdf_texts(tmp_path / "challan.pdf")
    per_copy = len(texts) // 3
    assert per_copy >= 2 and len(texts) == 3 * per_copy
    assert "Transporter copy" in texts[-1] and "Carton of item 80" in " ".join(texts)
    assert dict(r.items)["Goods"] == "80 lines: 3,240 cartons"   # 1 + 2 + ... + 80 = 80 x 81 / 2


def test_bad_input_is_refused(tmp_path):
    with pytest.raises(InputError, match="Description \\| Qty"):
        core.run(form(tmp_path, items=""), TODAY)
    with pytest.raises(InputError, match="Qty on line 1 must be greater than 0"):
        core.run(form(tmp_path, items="Cement | 0 | bags"), TODAY)
    with pytest.raises(InputError, match="valid number for Qty on line 2"):
        core.run(form(tmp_path, items="Cement | 5\nSand | two | trucks"), TODAY)
    with pytest.raises(InputError, match="English letters"):
        core.run(form(tmp_path, customer="نور بلڈرز"), TODAY)
    with pytest.raises(InputError, match="not a date"):
        core.run(form(tmp_path, date="31-02-2026"), TODAY)
    with pytest.raises(InputError, match="Challan number"):
        core.run(form(tmp_path, challan_no="DC 1; drop"), TODAY)
    assert not (tmp_path / "challan.pdf").exists()


def test_app_spec():
    assert app.SPEC["name"] == "Delivery Challan Maker"
    assert {i.id for i in app.SPEC["inputs"]} >= {"customer", "items", "copies", "out"}
