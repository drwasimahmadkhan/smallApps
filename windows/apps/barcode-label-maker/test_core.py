from pathlib import Path

import cv2
import numpy as np
import pytest
from pypdf import PdfReader

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
ROLL = "Label roll 50 x 25 mm (thermal printer)"
A4_65 = "A4 sheet, 65 labels (5 x 13, 38.1 x 21.2 mm)"


def form(tmp_path, **kw):
    v = {"items": "", "list_file": "", "symbology": core.AUTO, "sheet": ROLL, "start": "1", "shop": "", "currency": "Rs",
         "price": True, "outlines": False, "png": False, "out": str(tmp_path / "labels.pdf")}
    v.update(kw)
    return v


def scan(img) -> list[str]:
    """Decode with OpenCV's barcode reader (EAN/UPC), trying a few sizes as a phone camera would."""
    a = cv2.cvtColor(np.array(img.convert("L")), cv2.COLOR_GRAY2BGR)
    a = cv2.copyMakeBorder(a, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    det = cv2.barcode.BarcodeDetector()
    for f in (1, 0.5, 0.67, 0.8, 1.25):
        ok, texts, _types, _ = det.detectAndDecodeWithType(cv2.resize(a, None, fx=f, fy=f, interpolation=cv2.INTER_AREA))
        found = [t for t in texts if t] if ok else []
        if found:
            return found
    return []


def test_ean_check_digits_by_hand_and_labels_scan(tmp_path):
    # 4 0 0 6 3 8 1 3 3 3 9 3 with weights 1,3,1,3...: 4+0+0+18+3+24+1+9+3+9+9+9 = 89 -> check 1
    assert core.ean_check("400638133393") == 1
    # 9 6 3 8 5 0 7 with weights 3,1,3...: 27+6+9+8+15+0+21 = 86 -> check 4
    assert core.ean_full("9638507", 8) == "96385074"
    assert core.ean13_modules("4006381333931")[:10] == "1010001101"     # guard 101, then 0 as L-code 0001101
    assert len(core.ean13_modules("4006381333931")) == 95 and len(core.ean8_modules("96385074")) == 67
    r = app.compute(form(tmp_path, items="400638133393, Pencils, 50\n9638507", png=True))
    assert [row[:2] for row in r.rows] == [["4006381333931", "EAN-13"], ["96385074", "EAN-8"]]
    assert scan(core.render_png(*_design(r, "4006381333931"))) == ["4006381333931"]
    assert scan(core.render_png(*_design(r, "96385074"))) == ["96385074"]
    assert (tmp_path / "labels 4006381333931.png").is_file()


def _design(r, code):
    items = [{"code": code, "name": "", "price": None, "copies": 1}]
    pages, table, designs = core.make(items, core.AUTO, core.SHEETS[ROLL], "", "Rs", False, 1, False)
    return designs[code], 50, 25


def test_code128_values_by_hand():
    v = core.code128_values("PJJ123C")
    # Start B 104, P=48, J=42, J=42, 1=17, 2=18, 3=19, C=35 (character code - 32);
    # check = (104 + 1*48 + 2*42 + 3*42 + 4*17 + 5*18 + 6*19 + 7*35) mod 103 = 879 mod 103 = 55
    assert v == [104, 48, 42, 42, 17, 18, 19, 35, 55, 106]
    # all digits, even count: Start C and pairs; (105 + 12 + 2*34 + 3*56 + 4*78) = 665 mod 103 = 47
    assert core.code128_values("12345678") == [105, 12, 34, 56, 78, 47, 106]
    # letters then 4 digits at the end: switch to C (99); 104+51+86+159+52+495+60+294 = 1301 mod 103 = 65
    assert core.code128_values("SKU-1042") == [104, 51, 43, 53, 13, 99, 10, 42, 65, 106]
    m = core.code128_modules("PJJ123C")
    assert m.startswith("11010010000") and m.endswith("1100011101011")   # Start B and Stop patterns
    assert len(m) == 11 * 9 + 13


def test_sheet_layout_offsets_and_pdf(tmp_path):
    spots = core.positions(core.SHEETS[A4_65])
    # 5 x 38.1 + 4 x 2.54 = 200.66 mm, so (210 - 200.66) / 2 = 4.67 mm; 13 x 21.2 = 275.6, (297 - 275.6) / 2 = 10.7
    assert [round(c, 2) for c in spots[0]] == [4.67, 10.7]
    assert [round(c, 2) for c in spots[6]] == [45.31, 31.9]   # row 2, column 2: +40.64 across, +21.2 down
    r = app.compute(form(tmp_path, sheet=A4_65, start="64", shop="Ali Store",
                         items="SKU-1, Soap, 120, 3\n8901234567890, Tea 950g, \"1,250\""))
    items = dict(r.items)
    # labels 64 and 65 fill page 1, the 3rd soap and the tea go on page 2
    assert items["Labels"] == "4" and items["Pages"] == "2"
    pdf = PdfReader(str(tmp_path / "labels.pdf"))
    assert len(pdf.pages) == 2 and round(float(pdf.pages[0].mediabox.width), 1) == 595.3
    text = pdf.pages[1].extract_text()
    assert "Tea 950g" in text and "Rs 1,250" in text and "8901234567890" in text
    assert "Empty labels left on the last sheet: 63" in r.note
    ops = core.make([{"code": "SKU-1", "name": "", "price": None, "copies": 1}], core.AUTO, core.SHEETS[ROLL],
                    "", "Rs", False, 1, False)[0][0]
    narrowest = min(op[3] for op in ops if op[0] == "bar")
    assert abs(narrowest / core.DOT - round(narrowest / core.DOT)) < 1e-6   # whole printer dots on a roll


def test_list_file_columns(tmp_path):
    lst = tmp_path / "stock.csv"
    lst.write_text("Barcode,Product,MRP,Labels\n890123456789,Sugar 1kg,160,2\n,,,\nA-77,Salt,,1\n", encoding="utf-8")
    r = app.compute(form(tmp_path, list_file=str(lst), out=""))
    assert r.rows == [["8901234567890", "EAN-13", "Sugar 1kg", "Rs 160", 2], ["A-77", "Code 128", "Salt", "", 1]]
    assert (tmp_path / "barcode labels.pdf").is_file()
    # EAN-13 0123456789012 typed in Excel as a number loses its 0: 123456789012. Its last digit 2 is the check
    # digit of 0 + the first 11 (from the right 1x3+0+9x3+8+7x3+6+5x3+4+3x3+2+1x3+0 = 98 -> 2): refused, not guessed
    lost = tmp_path / "lost.csv"
    lost.write_text("Code,Name\n123456789012,Cola\n", encoding="utf-8")
    with pytest.raises(InputError, match="leading 0"):
        app.compute(form(tmp_path, list_file=str(lost), out=""))


def test_bad_input_refused_with_friendly_messages(tmp_path):
    with pytest.raises(InputError, match="should end in 1"):
        app.compute(form(tmp_path, items="4006381333932"))
    with pytest.raises(InputError, match="digits only"):
        app.compute(form(tmp_path, items="ABC123", symbology=core.EAN13))
    with pytest.raises(InputError, match="cannot print"):
        app.compute(form(tmp_path, items="123, \u0686\u0627\u0626\u06d2"))
    with pytest.raises(InputError, match="label at least"):
        app.compute(form(tmp_path, items="ABCDEFGHIJKLMNOPQRSTUVWXYZ-0123456789", sheet="Label roll 38 x 25 mm (thermal printer)"))
    with pytest.raises(InputError, match="Copies"):
        app.compute(form(tmp_path, items="SKU-1, Soap, 10, many"))
    with pytest.raises(InputError, match="without a comma"):
        app.compute(form(tmp_path, items="SKU-1, Soap, 1,250"))   # price 1,250 or price 1 and 250 copies?
    with pytest.raises(InputError, match="Type the products"):
        app.compute(form(tmp_path, items="  \n"))
    with pytest.raises(InputError, match="at most 5,000"):
        app.compute(form(tmp_path, items="\n".join(f"S{i}, x, 1, 500" for i in range(11))))
    with pytest.raises(InputError, match="Start at label number"):
        app.compute(form(tmp_path, items="S1", sheet=A4_65, start="66"))
    assert not (tmp_path / "labels.pdf").exists()


def test_grouped_prices_and_commas_between_parts(tmp_path):
    # "8,400" in quotes is one price; "100,30" typed without spaces is price 100 and 30 copies (30 is no
    # thousands group); a bare "8,400" is refused because it could be price 8 and 400 copies.
    r = app.compute(form(tmp_path, items='SKU-9, Ghee 5kg, "8,400", 2\nSKU-1,Soap,100,30'))
    assert r.rows == [["SKU-9", "Code 128", "Ghee 5kg", "Rs 8,400", 2], ["SKU-1", "Code 128", "Soap", "Rs 100", 30]]
    assert dict(r.items)["Labels"] == "32"                       # 2 + 30
    for bad in ("SKU-9, Ghee 5kg, 8,400, 2", "SKU-9, Ghee, 1,25,000", "SKU-9,Ghee,100,300"):
        with pytest.raises(InputError, match="without a comma"):
            app.compute(form(tmp_path, items=bad))


def test_twelve_digits_that_may_be_a_upc_code_are_not_guessed(tmp_path):
    # UPC-A 036000291452 (on imported packs): 0+3+0+6+... from the right 2 is its own check digit, so as EAN-13
    # it is 0036000291452. Adding another check digit would print a wrong code, so the app asks for 13 digits.
    # By hand, 003600029145 from the right with weights 3,1,3,1...: 15+4+3+9+6+0+0+0+18+3+0+0 = 58 -> check 2
    assert core.ean_check("003600029145") == 2
    with pytest.raises(InputError, match="0036000291452 for the UPC code"):
        app.compute(form(tmp_path, items="036000291452, Imported soup"))
    r = app.compute(form(tmp_path, items="0036000291452, Imported soup"))
    assert r.rows[0][:2] == ["0036000291452", "EAN-13"]
    with pytest.raises(InputError, match="Code 128 for your shop's own number"):
        app.compute(form(tmp_path, items="12345678"))  # 7*3+6+5*3+4+3*3+2+1*3 = 60 -> 1234567 ends in 0, not 8
