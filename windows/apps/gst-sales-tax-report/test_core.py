from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

SALES = """Date,Invoice no,Customer,Amount,Tax rate,Buyer NTN
01-11-2026,1,Ali Traders,"1,180",,1234567-8
15-11-2026,2,Walk-in,590,,
03-12-2026,3,Bilal Co,2360,18%,7654321-0
05-12-2026,4,Walk-in,1000,exempt,
10-12-2026,5,Ali Traders,-1180,,1234567-8
20-12-2026,6,Sara,1170,17,
"""


def sales(tmp_path, body=SALES, name="sales.csv"):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


def form(path, **kw):
    v = {"file": str(path), "mode": core.INCLUSIVE, "rate": "18", "further": "4", "input_tax": "300", "start": "",
         "end": "", "group": core.GROUPS[0]}
    v.update(kw)
    return v


def test_month_report_worked_by_hand(tmp_path):
    r = core.run(form(sales(tmp_path)))
    items = dict(r.items)
    # 1,180 at 18% incl. = 1,000 + 180; 590 = 500 + 90 (+4% further = 20, no NTN); 2,360 = 2,000 + 360;
    # 1,000 exempt; return -1,180 = -1,000 - 180; 1,170 at 17% = 1,000 + 170 (+40 further).
    assert items["Sales before tax"] == "Rs 4,500"
    assert items["Output tax"] == "Rs 620"
    assert items["Further tax (4% on unregistered buyers)"] == "Rs 60"
    assert items["Sales tax payable"] == "Rs 380"          # 620 + 60 - 300 input tax
    assert items["Sales including tax"] == "Rs 5,180"
    assert r.rows[0] == ["Nov 2026", 2, 0, "Rs 1,500", "Rs 270", "Rs 20", "Rs 1,790"]
    assert r.rows[1] == ["Dec 2026", 4, 1, "Rs 3,000", "Rs 350", "Rs 40", "Rs 3,390"]
    assert r.rows[-1][0] == "Total" and r.rows[-1][1] == 6


def test_by_rate_and_buyer_and_dates(tmp_path):
    p = sales(tmp_path)
    r = core.run(form(p, group=core.GROUPS[1]))
    assert [row[0] for row in r.rows[:-1]] == ["0% / exempt", "17%", "18%"]
    assert r.rows[2][1:6] == [4, 1, "Rs 2,500", "Rs 450", "Rs 20"]
    r = core.run(form(p, group=core.GROUPS[2]))
    assert r.rows[0][:5] == ["Registered buyers", 3, 1, "Rs 2,000", "Rs 360"]
    assert r.rows[1][:5] == ["Unregistered buyers", 3, 0, "Rs 2,500", "Rs 260"]
    r = core.run(form(p, start="01-12-2026", end="31-12-2026", input_tax="1000"))
    items = dict(r.items)
    assert items["Excess input tax to carry forward"] == "Rs 610"   # 350 + 40 - 1,000
    assert "2 sale(s) outside the dates" in r.note


def test_before_tax_amounts_rounding_and_own_tax_column(tmp_path):
    p = sales(tmp_path, "Date,Total\n02-12-2026,1000\n02-12-2026,99.99\n", "b.csv")
    r = core.run(form(p, mode=core.EXCLUSIVE, further="0", input_tax="0"))
    # 18% of 1,000 = 180; 18% of 99.99 = 17.9982 -> 18.00
    assert dict(r.items)["Output tax"] == "Rs 198"
    assert "has no tax rate column" in r.note
    # 99.99 including 17%: 9,999 paisa x 100 / 117 = 8,546.15 -> Rs 85.46 value, Rs 14.53 tax.
    q = sales(tmp_path, "Date,Amount,Tax rate\n02-12-2026,99.99,17\n", "c.csv")
    assert dict(core.run(form(q, further="0", input_tax="0")).items)["Output tax"] == "Rs 14.53"
    t = sales(tmp_path, "Date,Amount,Sales tax\n02-12-2026,1000,180\n03-12-2026,500,100\n", "d.csv")
    r = core.run(form(t, mode=core.EXCLUSIVE, further="0", input_tax="0"))
    assert dict(r.items)["Output tax"] == "Rs 280"
    assert "1 row(s) have a tax more than Re 1 away" in r.note   # 18% of 500 is 90, not 100


def test_bad_input_is_refused(tmp_path):
    with pytest.raises(InputError, match="no Amount column"):
        core.run(form(sales(tmp_path, "Date,Price\n01-12-2026,5\n", "x.csv")))
    with pytest.raises(InputError, match="Row 3 of y.csv: Enter a valid number for Amount"):
        core.run(form(sales(tmp_path, "Date,Amount\n01-12-2026,5\n02-12-2026,five\n", "y.csv"), further="0"))
    with pytest.raises(InputError, match="at most 100"):
        core.run(form(sales(tmp_path), rate="150"))
    with pytest.raises(InputError, match="Further tax needs"):
        core.run(form(sales(tmp_path, "Date,Amount\n01-12-2026,5\n", "z.csv")))
    with pytest.raises(InputError, match="Excel file"):
        core.run(form(tmp_path / "sales.xlsx"))
    with pytest.raises(InputError, match="From date is after"):
        core.run(form(sales(tmp_path), start="31-12-2026", end="01-12-2026"))
    with pytest.raises(InputError, match="No sales"):
        core.run(form(sales(tmp_path), start="01-01-2027"))
    assert app.SPEC["name"] == "GST/Sales Tax Report"
