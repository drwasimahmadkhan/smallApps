from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)
BOOK = """Date,Job no,Entry,Customer,Phone,Vehicle / item,Description,Qty,Rate,Amount
01-12-2026,J-1,New job,Ali Raza,0300-1234567,Corolla LEA-1234,"Engine noise, oil change",,,15000
01-12-2026,J-1,Part,,,,Engine oil 4 litre,1,6500,6500
01-12-2026,J-1,Part,,,,Oil filter,1,950,
02-12-2026,J-1,Labour,,,,Tappet adjustment,1.5,2000,3000
02-12-2026,J-1,Part,,,,Spark plug,4,850,3400
03-12-2026,J-1,Payment,,,,,,,5000
03-12-2026,J-1,Status,,,,Ready,,,
05-12-2026,J-2,New job,Sara Khan,,Honda CD70,Brakes weak,,,
05-12-2026,J-2,Labour,,,,Brake service,1,300,300
05-12-2026,J-2,Part,,,,Brake shoe,1,1200,1200
05-12-2026,J-2,Discount,,,,,,,100
05-12-2026,J-2,Payment,,,,,,,1400
05-12-2026,J-2,Status,,,,Delivered,,,
"""


def book(tmp_path, body=BOOK):
    p = tmp_path / "jobs.csv"
    p.write_text(body, encoding="utf-8")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.OPEN, "job": "", "customer": "", "phone": "", "vehicle": "",
         "description": "", "qty": "1", "rate": "", "amount": "", "status": "In progress", "date": "", "start": "",
         "end": "", "business": "Ustad Garage", "details": "Main Road, Lahore", "out": ""}
    v.update(kw)
    return v


def test_job_card_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path), action=core.CARD, job="j1"), TODAY)
    # Parts 6,500 + 950 + 4 x 850 = 10,850; labour 1.5 h x 2,000 = 3,000; bill 13,850; paid 5,000.
    items = dict(r.items)
    assert r.items[0] == ("J-1 Ali Raza", "Rs 8,850 due")
    assert items["Parts"] == "Rs 10,850" and items["Labour"] == "Rs 3,000"
    assert items["Bill"] == "Rs 13,850 (estimate was Rs 15,000)"
    assert items["Status"] == "Ready since 03-Dec-2026"
    assert r.rows[2] == ["02-Dec-2026", "Labour", "Tappet adjustment", "1.5", "Rs 2,000", "Rs 3,000"]


def test_open_and_all_jobs(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p), TODAY)
    assert r.rows == [["J-1", "01-Dec-2026", "Ali Raza", "Corolla LEA-1234", "Ready", 16, "Rs 10,850", "Rs 3,000",
                       "Rs 13,850", "Rs 8,850 due"]]
    r = core.run(form(p, action=core.ALL), TODAY)
    items = dict(r.items)
    # J-2: 300 + 1,200 - 100 discount = 1,400, paid 1,400.
    assert r.rows[1][-2:] == ["Rs 1,400", "Paid"]
    assert items["Parts billed"] == "Rs 12,050" and items["Labour billed"] == "Rs 3,300"
    assert items["Still to collect"] == "Rs 8,850"
    assert len(core.run(form(p, action=core.ALL, start="02-12-2026"), TODAY).rows) == 1


def test_add_entries_and_pdf(tmp_path):
    p = tmp_path / "new.csv"
    r = core.run(form(p, action="Add: New job", customer="Bilal", vehicle="Suzuki Mehran", description="AC not cooling"),
                 TODAY)
    assert r.items[0] == ("J-1 Bilal", "Paid")
    core.run(form(p, action="Add: Part", job="J-1", description="AC gas", qty="1", rate="3,500"), TODAY)
    r = core.run(form(p, action="Add: Labour", job="J-1", description="Gas charging", qty="", rate="1000"), TODAY)
    assert r.items[0] == ("J-1 Bilal", "Rs 4,500 due")
    assert p.read_text(encoding="utf-8-sig").splitlines()[-1] == "17-Dec-2026,J-1,Labour,,,,Gas charging,1,1000,1000"
    out = tmp_path / "card.pdf"
    r = core.run(form(p, action=core.CARD, job="J-1", out=str(out)), TODAY)
    text = pdf_texts(out)[0]
    assert "JOB CARD" in text and "AC gas" in text and "Ustad Garage" in text
    assert "Four Thousand Five Hundred Rupees only" in text
    assert "Job card saved to" in r.note


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="delivered on 05-Dec-2026"):
        core.run(form(p, action="Add: Part", job="J-2", description="Chain", rate="900"), TODAY)
    with pytest.raises(InputError, match="no job J-7"):
        core.run(form(p, action="Add: Payment", job="J-7", amount="100"), TODAY)
    with pytest.raises(InputError, match="valid number for Rate"):
        core.run(form(p, action="Add: Part", job="J-1", description="Bolt", rate="ten"), TODAY)
    with pytest.raises(InputError, match="before job J-1 was opened"):
        core.run(form(p, action="Add: Payment", job="J-1", amount="100", date="30-11-2026"), TODAY)
    with pytest.raises(InputError, match="Enter the customer"):
        core.run(form(p, action="Add: New job", vehicle="Bike"), TODAY)
    with pytest.raises(InputError, match="Row 3 of the book: Amount 6000 is not Qty 1 x Rate 6500"):
        core.run(form(book(tmp_path, BOOK.replace("1,6500,6500", "1,6500,6000"))), TODAY)
    with pytest.raises(InputError, match="discount"):
        core.run(form(book(tmp_path, BOOK.replace("Discount,,,,,,,100", "Discount,,,,,,,9000"))), TODAY)
    assert app.SPEC["tagline"] == "Repair jobs with parts and labour"
