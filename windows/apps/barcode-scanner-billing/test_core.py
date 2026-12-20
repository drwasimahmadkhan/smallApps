from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = datetime(2026, 12, 17, 10, 30)
# Codes with valid GS1 check digits: the EAN-13, UPC-A and EAN-8 examples from the GS1 / Wikipedia articles.
PRODUCTS = ("Barcode,Name,Price\n4006381333931,Pencil HB,25\n036000291452,Tissue box,180\n"
            "96385074,Mineral water 1.5L,95\nSKU-001,Bread,150\n")
SCANS = "4006381333931\n4006381333931\n\n0036000291452\n3*96385074\nSKU-001\n-4006381333931\n"


@pytest.fixture
def shop(tmp_path):
    p = tmp_path / "Products.csv"
    p.write_text(PRODUCTS, encoding="utf-8")
    return tmp_path


def bill(shop, **kw):
    v = {"products": str(shop / "Products.csv"), "scans": SCANS, "discount": "", "tax": 0, "round": True,
         "cash": "", "shop": "Al-Madina Store", "sales": str(shop / "Sales.csv"), "save": False}
    v.update(kw)
    return core.run(v, NOW)


def test_check_digits_from_the_gs1_examples():
    assert core.check_digit_ok("4006381333931") is True      # EAN-13
    assert core.check_digit_ok("036000291452") is True       # UPC-A
    assert core.check_digit_ok("96385074") is True           # EAN-8
    assert core.check_digit_ok("4006381333932") is False
    assert core.check_digit_ok("SKU-001") is None and core.check_digit_ok("12345") is None


def test_bill_with_discount_and_change_worked_by_hand(shop):
    res = bill(shop, discount="5%", cash="1,000")
    # pencil 2 - 1 = 1 x 25, tissue 1 x 180 (13-digit scan of a 12-digit code), water 3 x 95 = 285, bread 150
    assert res.rows == [["Pencil HB", "4006381333931", 1, "Rs 25", "Rs 25"],
                        ["Tissue box", "036000291452", 1, "Rs 180", "Rs 180"],
                        ["Mineral water 1.5L", "96385074", 3, "Rs 95", "Rs 285"],
                        ["Bread", "SKU-001", 1, "Rs 150", "Rs 150"]]
    items = dict(res.items)
    # subtotal 640, 5% = 32 off, total 608, change from 1000 = 392
    assert items["Subtotal"] == "Rs 640" and items["Discount 5%"] == "Rs 32"
    assert items["Total"] == "Rs 608" and items["Change to give"] == "Rs 392" and items["Items"] == "4 (6 pieces)"
    lines = res.text.splitlines()
    assert lines[0] == "Al-Madina Store".center(40).rstrip()
    assert "Mineral water 1.5L" in lines and "  3 x 95" + "285".rjust(32) in lines
    assert "TOTAL Rs" + "608".rjust(32) in lines and all(len(ln) <= 40 for ln in lines)


def test_tax_and_rounding(shop):
    res = bill(shop, tax="17", cash="1000")
    items = dict(res.items)
    # 17% of 640 = 108.80; 748.80 rounds to 749 (+0.20); change from 1000 = 251
    assert items["Sales tax 17%"] == "Rs 108.80" and items["Rounding"] == "+Rs 0.20"
    assert items["Total"] == "Rs 749" and items["Change to give"] == "Rs 251"
    exact = dict(bill(shop, tax="17", round=False).items)
    assert exact["Total"] == "Rs 748.80" and "Rounding" not in exact
    assert dict(bill(shop, discount="40").items)["Total"] == "Rs 600"


def test_saved_bills_are_numbered_rows_in_the_sales_book(shop):
    r1 = bill(shop, save=True, discount="5%", cash="1000")
    assert "Saved as bill 1 in row 2" in r1.note and r1.text.splitlines()[1].startswith("Bill 1 ")
    r2 = bill(shop, save=True, scans="SKU-001\n")
    assert "Saved as bill 2 in row 3" in r2.note and dict(r2.items)["Items"] == "1 (1 piece)"
    lines = (shop / "Sales.csv").read_text(encoding="utf-8-sig").splitlines()
    assert lines[0] == ",".join(core.SALES_COLUMNS)
    assert lines[1] == ("17-Dec-2026,10:30,1,4,6,640,32,0,0,608,1000,392,"
                        "1 x Pencil HB; 1 x Tissue box; 3 x Mineral water 1.5L; 1 x Bread")
    assert lines[2] == "17-Dec-2026,10:30,2,1,1,150,0,0,0,150,,,1 x Bread"


def test_codes_match_as_gtin_even_when_excel_dropped_the_leading_zero(shop):
    (shop / "Products.csv").write_text("Barcode,Name,Price\n36000291452,Tissue box,180\n", encoding="utf-8")
    res = bill(shop, scans="036000291452\n0036000291452\n")              # UPC-A and its EAN-13 form
    assert res.rows == [["Tissue box", "36000291452", 2, "Rs 180", "Rs 360"]]
    (shop / "Products.csv").write_text("Barcode,Name,Price\n036000291452,Tissue,180\n36000291452,Tissue box,180\n",
                                       encoding="utf-8")
    with pytest.raises(InputError, match="036000291452 / 36000291452 is in the product file twice"):
        bill(shop, scans="036000291452\n")


def test_wrong_scans_and_files_are_refused_with_the_reason(shop):
    with pytest.raises(InputError, match=r"line 2: 4006381333932 is not in the product file \(its check digit is wrong"):
        bill(shop, scans="SKU-001\n4006381333932\n12345\n")
    with pytest.raises(InputError, match="line 3: 12345 is not in the product file$"):
        bill(shop, scans="SKU-001\n4006381333932\n12345\n")
    with pytest.raises(InputError, match="taken off more times"):
        bill(shop, scans="SKU-001\n-SKU-001\n-SKU-001\n")
    with pytest.raises(InputError, match="at least one barcode"):
        bill(shop, scans="\n  \n")
    with pytest.raises(InputError, match="less than the total"):
        bill(shop, cash="500")
    with pytest.raises(InputError, match="more than the bill"):
        bill(shop, discount="700")
    with pytest.raises(InputError, match="Discount \\(%\\) must be at most 100"):
        bill(shop, discount="150%")
    with pytest.raises(InputError, match="Sales tax"):
        bill(shop, tax="-2")
    (shop / "Big.csv").write_text("Barcode,Name,Price\nG1,Gold set,900000000000\n", encoding="utf-8")
    with pytest.raises(InputError, match="more than Rs 1,000,000,000,000"):
        bill(shop, products=str(shop / "Big.csv"), scans="2*G1\n")
    (shop / "Products.csv").write_text(PRODUCTS + "4.00638E+12,Eraser,20\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 6 of the product file: the barcode 4.00638E\\+12 was changed by Excel"):
        bill(shop)
    (shop / "Products.csv").write_text(PRODUCTS + "SKU-001,Bun,40\n", encoding="utf-8")
    with pytest.raises(InputError, match="SKU-001 is in the product file twice \\(rows 5 and 6\\)"):
        bill(shop)
    assert not (shop / "Sales.csv").exists()
