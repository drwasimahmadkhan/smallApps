from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
ITEMS = "Ceiling fan 56 inch | 4 | 8,500\nLED bulb 12W\t25\t349.99\nCopper wire 7/29 (coil) | 1.5 | Rs 12400"


def form(tmp_path, **kw):
    v = {"customer": "Al-Noor Builders", "customer_details": "Plot 5, DHA Phase 6\nLahore", "subject": "",
         "items": ITEMS, "discount": "5%", "tax": "18", "valid_days": "15", "date": "16-12-2026", "quote_no": "",
         "business": "Raza Electric Store", "business_details": "Hall Road, Lahore", "terms": "50% advance.",
         "register": str(tmp_path / "quotes.csv"), "out": ""}
    v.update(kw)
    return v


def test_totals_worked_by_hand(tmp_path):
    r = core.run(form(tmp_path), TODAY)
    items = dict(r.items)
    # 4 x 8,500 = 34,000; 25 x 349.99 = 8,749.75; 1.5 x 12,400 = 18,600 -> 61,349.75
    # 5% discount = 3,067.4875 -> 3,067.49; 58,282.26 x 18% = 10,490.8068 -> 10,490.81; total 68,773.07
    assert items["Subtotal"] == "Rs 61,349.75" and items["Discount (5%)"] == "Rs 3,067.49"
    assert items["Sales tax (18%)"] == "Rs 10,490.81" and items["Total"] == "Rs 68,773.07"
    assert items["In words"] == "Sixty Eight Thousand Seven Hundred Seventy Three Rupees and 7 Paisa only"
    assert items["Quote"] == "Q-1 for Al-Noor Builders, 16-Dec-2026, valid till 31-Dec-2026"
    assert r.rows[1] == [2, "LED bulb 12W", "25", "Rs 349.99", "Rs 8,749.75"]
    pdf = tmp_path / "Quotation Q-1 - Al-Noor Builders.pdf"
    text = pdf_texts(pdf)[0]
    assert "Total (Rs) 68,773.07" in text and "3 Copper wire 7/29 (coil) 1.5 12,400 18,600" in text


def test_rupee_discount_no_tax_and_amount_in_words():
    t = core.totals(core.items("Cement bag | 100 | 1,250"), "Rs 2,500", "0")
    # 125,000 - 2,500 = 122,500 and no tax
    assert (t["sub"], t["disc"], t["tax"], t["total"]) == (12_500_000, 250_000, 0, 12_250_000)
    assert core.words(12_250_000) == "One Lakh Twenty Two Thousand Five Hundred Rupees only"
    assert core.words(250_000_000_00) == "Twenty Five Crore Rupees only"
    assert core.next_number([(2, {"Quote no": "Q-0009"}), (3, {"Quote no": "Q-0012"})]) == "Q-0013"


def test_register_numbers_in_turn_and_nothing_is_overwritten(tmp_path):
    core.run(form(tmp_path), TODAY)
    r = core.run(form(tmp_path, customer="Mr. Kamran Shah", discount="", tax="0"), TODAY)
    assert dict(r.items)["Total"] == "Rs 61,349.75"
    reg = (tmp_path / "quotes.csv").read_text(encoding="utf-8-sig").splitlines()
    assert reg[1] == "Q-1,16-Dec-2026,Al-Noor Builders,3,68773.07,31-Dec-2026,Quotation Q-1 - Al-Noor Builders.pdf"
    assert reg[2].startswith("Q-2,16-Dec-2026,Mr. Kamran Shah,3,61349.75,")
    out = tmp_path / "mine.pdf"
    out.write_bytes(b"keep me")
    r = core.run(form(tmp_path, out=str(out), quote_no="Q-50"), TODAY)
    assert out.read_bytes() == b"keep me" and (tmp_path / "mine (2).pdf").is_file()
    many = "\n".join(f"Item {i} with a long description that wraps onto a second line in the PDF table | 1 | 10"
                     for i in range(1, 81))
    r = core.run(form(tmp_path, items=many, discount="", tax="0", register="", out=str(tmp_path / "long")), TODAY)
    assert dict(r.items)["Total"] == "Rs 800" and len(pdf_texts(Path(dict(r.items)["Saved as"].split(" (")[0]))) > 1


def test_bad_input_is_refused_and_nothing_is_written(tmp_path):
    core.run(form(tmp_path), TODAY)
    before = sorted(p.name for p in tmp_path.iterdir())
    reg = (tmp_path / "quotes.csv").read_bytes()
    for kw, msg in ((dict(items=""), "Type the items"), (dict(items="Fan, 4, 8500"), "Description \\| Qty \\| Rate"),
                    (dict(items="Fan | four | 8500"), "valid number for Qty on item line 1"),
                    (dict(items="Fan | 0 | 8500"), "greater than 0"), (dict(items="Fan | 1 | -5"), "at least 0"),
                    (dict(discount="120%"), "at most 100"), (dict(discount="99999999"), "more than the subtotal"),
                    (dict(tax="eighteen"), "valid number"), (dict(customer=""), "Enter the customer"),
                    (dict(customer="\u0627\u062d\u0645\u062f"), "English letters"),
                    (dict(quote_no="Q-1"), "already in the register"), (dict(valid_days="0"), "at least 1"),
                    (dict(date="31-02-2026"), "not a date"), (dict(customer="=1+1"), "formula")):
        with pytest.raises(InputError, match=msg):
            core.run(form(tmp_path, **kw), TODAY)
    assert sorted(p.name for p in tmp_path.iterdir()) == before
    assert (tmp_path / "quotes.csv").read_bytes() == reg


def test_spec():
    assert app.SPEC["name"] == "Quotation Generator (desktop)" and app.SPEC["tagline"] == "Quotes saved as PDF"
    assert len(app.SPEC["inputs"]) == 14
