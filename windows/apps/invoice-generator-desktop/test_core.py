from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)
ITEMS = "Rice bag 25kg | 10 | 6,250\nCooking oil 5L\t6\t2875.50\nSugar 1kg | 40 | Rs 152.75"


def form(tmp_path, **kw):
    v = {"customer": "Madina General Store", "customer_details": "Saddar, Rawalpindi", "items": ITEMS,
         "discount": "2%", "tax": "17", "paid": "50,000", "terms_days": "15", "date": "17-12-2026",
         "invoice_no": "", "reference": "PO 4471", "business": "Khan Traders", "business_details": "Raja Bazar",
         "payment": "Bank: Meezan Bank, account title Khan Traders", "terms": "Goods once sold will not be taken back.",
         "register": str(tmp_path / "invoices.csv"), "out": ""}
    v.update(kw)
    return v


def test_totals_balance_and_due_date_by_hand(tmp_path):
    r = core.run(form(tmp_path), TODAY)
    items = dict(r.items)
    # 10 x 6,250 = 62,500; 6 x 2,875.50 = 17,253; 40 x 152.75 = 6,110 -> 85,863
    # 2% = 1,717.26 -> 84,145.74; 17% = 14,304.7758 -> 14,304.78; total 98,450.52; less 50,000 = 48,450.52
    assert items["Subtotal"] == "Rs 85,863" and items["Discount (2%)"] == "Rs 1,717.26"
    assert items["Sales tax (17%)"] == "Rs 14,304.78" and items["Total"] == "Rs 98,450.52"
    assert items["Balance due"] == "Rs 48,450.52 (Part paid)"
    assert items["In words"] == "Ninety Eight Thousand Four Hundred Fifty Rupees and 52 Paisa only"
    assert items["Invoice"] == "INV-1 for Madina General Store, 17-Dec-2026, due 01-Jan-2027"
    text = pdf_texts(tmp_path / "Invoice INV-1 - Madina General Store.pdf")[0]
    for piece in ("INVOICE", "Bill to:", "Total (Rs) 98,450.52", "Received -50,000", "Balance due (Rs) 48,450.52",
                  "Payment details", "Meezan Bank", "Reference: PO 4471", "Due date: 01-Jan-2027"):
        assert piece in text, piece


def test_register_numbers_in_turn_and_never_overwrites(tmp_path):
    core.run(form(tmp_path), TODAY)
    r = core.run(form(tmp_path, paid="", discount="", tax="0", terms_days="0"), TODAY)
    items = dict(r.items)
    assert items["Invoice"] == "INV-2 for Madina General Store, 17-Dec-2026, due on receipt"
    assert items["Balance due"] == "Rs 85,863 (Unpaid)"
    reg = (tmp_path / "invoices.csv").read_text(encoding="utf-8-sig").splitlines()
    assert reg[0] == "Invoice no,Date,Customer,Items,Total,Received,Balance due,Due date,PDF file"
    assert reg[1] == ("INV-1,17-Dec-2026,Madina General Store,3,98450.52,50000,48450.52,01-Jan-2027,"
                      "Invoice INV-1 - Madina General Store.pdf")
    assert reg[2].startswith("INV-2,17-Dec-2026,Madina General Store,3,85863,0,85863,On receipt,")
    (tmp_path / "mine.pdf").write_bytes(b"keep")
    r = core.run(form(tmp_path, out=str(tmp_path / "mine.pdf"), invoice_no="INV-0099", paid="98450.52"), TODAY)
    assert (tmp_path / "mine.pdf").read_bytes() == b"keep" and (tmp_path / "mine (2).pdf").is_file()
    assert dict(r.items)["Balance due"] == "Rs 0 (Paid in full)"
    assert core.next_number(core.read_book(tmp_path / "invoices.csv", core.REGISTER)) == "INV-0100"


def test_long_invoice_runs_over_pages(tmp_path):
    many = "\n".join(f"Spare part number {i} with a long description that wraps in the table | 2 | 99.50"
                     for i in range(1, 91))
    r = core.run(form(tmp_path, items=many, discount="", tax="0", paid="", register="",
                      out=str(tmp_path / "long.pdf")), TODAY)
    assert dict(r.items)["Total"] == "Rs 17,910"     # 90 x 2 x 99.50
    texts = pdf_texts(tmp_path / "long.pdf")
    assert len(texts) > 1 and "page 2 of" in texts[1] and "Total (Rs) 17,910" in texts[-1]


def test_bad_input_is_refused_and_nothing_is_written(tmp_path):
    core.run(form(tmp_path), TODAY)
    before = sorted(p.name for p in tmp_path.iterdir())
    reg = (tmp_path / "invoices.csv").read_bytes()
    for kw, msg in ((dict(items=""), "Type the items"), (dict(items="Fan, 4, 8500"), "Description \\| Qty \\| Rate"),
                    (dict(items="Fan | four | 8500"), "valid number"), (dict(items="Fan | 1 | -5"), "at least 0"),
                    (dict(paid="200000"), "more than the invoice total"), (dict(paid="abc"), "valid number"),
                    (dict(discount="101%"), "at most 100"), (dict(tax="x"), "valid number"),
                    (dict(customer=""), "Enter the customer"), (dict(customer="\u0639\u0644\u06cc"), "English letters"),
                    (dict(invoice_no="INV-1"), "already in the register"), (dict(invoice_no="INV 1"), "should be like"),
                    (dict(terms_days="400"), "at most 365"), (dict(date="32-12-2026"), "not a date"),
                    (dict(register=str(tmp_path / "book.xlsx")), "Excel file")):
        with pytest.raises(InputError, match=msg):
            core.run(form(tmp_path, **kw), TODAY)
    assert sorted(p.name for p in tmp_path.iterdir()) == before
    assert (tmp_path / "invoices.csv").read_bytes() == reg


def test_spec():
    assert app.SPEC["name"] == "Invoice Generator (desktop)" and app.SPEC["tagline"] == "Invoices saved as PDF offline"
