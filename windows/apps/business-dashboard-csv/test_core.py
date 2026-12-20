from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

SALES = """Date,Item,Qty,Rate,Amount,Payment
01-10-2026,Sugar 1 kg,2,150,300,Cash
15-10-2026,Rice,1,700,700,Card
03-11-2026,Sugar 1 kg,5,150,750,Cash
20-11-2026,Tea & Biscuits,2,450,900,JazzCash
21-11-2026,Rice,1,700,700,cash
05-12-2026,Sugar 1 kg,10,150,"1,500",Cash
06-12-2026,Tea & Biscuits,1,450,-450,Cash
"""


def sales(tmp_path, body=SALES):
    p = tmp_path / "sales.csv"
    p.write_text(body, encoding="utf-8")
    return p


def form(path, **kw):
    v = {"file": str(path), "period": "Month", "start": "", "end": "", "top": "10", "save": True, "out": ""}
    v.update(kw)
    return v


def test_month_totals_worked_by_hand(tmp_path):
    r = core.run(form(sales(tmp_path)))
    items = dict(r.items)
    # 300 + 700 + 750 + 900 + 700 + 1,500 - 450 = 4,400 net; 6 sales of 4,850 = 808.33 each; 450 returned.
    assert items["Net sales"] == "Rs 4,400" and items["Sales"] == "6" and items["Average sale"] == "Rs 808.33"
    assert items["Returns"] == "Rs 450"
    assert items["Best month"] == "Nov 2026 (Rs 2,350)"
    assert items["Top item"] == "Sugar 1 kg (Rs 2,550)"
    # Oct 1,000; Nov 2,350 (+135.00%); Dec 1,500 - 450 = 1,050: (1,050 - 2,350) / 2,350 = -55.32%.
    # Average sale = sales before returns / number of sales, as at the top: Dec has one sale of 1,500.
    assert r.rows == [["Oct 2026", "Rs 1,000", 2, "Rs 500", ""],
                      ["Nov 2026", "Rs 2,350", 3, "Rs 783.33", "+135.00%"],
                      ["Dec 2026", "Rs 1,050", 1, "Rs 1,500", "-55.32%"]]


def test_dashboard_page_has_charts(tmp_path):
    p = sales(tmp_path)
    r = core.run(form(p))
    page = (tmp_path / "sales dashboard.html").read_text(encoding="utf-8")
    assert page.count("<svg") == 4                      # by month, top items, payment, weekday
    assert "Tea &amp; Biscuits" in page and "Tea & Biscuits" not in page   # names are escaped
    assert 'class="neg"' in page                        # the weekday with only a return (Sunday) is red
    assert "Cash: Rs 2,800" in page                     # 300 + 750 + 700 + 1,500 - 450 ("cash" is Cash)
    assert "Saturday: Rs 2,200" in page and "Thursday: Rs 1,000" in page
    assert "Charts saved to" in r.note
    core.run(form(p))
    assert (tmp_path / "sales dashboard (2).html").is_file()    # never over the first one


def test_weeks_days_gaps_and_qty_rate(tmp_path):
    body = "Sale date,Product,Quantity,Price\n02-12-2026,Pen,3,20.50\n16-12-2026,Pen,1,20.50\n"
    p = sales(tmp_path, body)
    r = core.run(form(p, period="Week", save=False))
    # 3 x 20.50 = 61.50 in the week of Mon 30 Nov; nothing in the week of 7 Dec (shown as 0); 20.50 on 14 Dec week.
    assert [row[:3] for row in r.rows] == [["Week of 30-Nov-2026", "Rs 61.50", 1], ["Week of 07-Dec-2026", "Rs 0", 0],
                                          ["Week of 14-Dec-2026", "Rs 20.50", 1]]
    assert r.rows[1][4] == "-100.00%" and r.rows[2][4] == "n/a"
    assert not list(tmp_path.glob("*.html"))
    r = core.run(form(sales(tmp_path), period="Day", start="05-12-2026", save=False))
    assert [row[0] for row in r.rows] == ["05-Dec-2026", "06-Dec-2026"] and "5 row(s) outside" in r.note


def test_bad_input_is_refused(tmp_path):
    bad = tmp_path / "b.csv"
    bad.write_text("Date,Item\n01-12-2026,Pen\n", encoding="utf-8")
    with pytest.raises(InputError, match="needs an Amount column"):
        core.run(form(bad))
    bad.write_text("Date,Amount\n01-12-2026,ten\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of b.csv: Enter a valid number for Amount"):
        core.run(form(bad))
    bad.write_text("Date,Amount\n32-12-2026,10\n", encoding="utf-8")
    with pytest.raises(InputError, match="not a date"):
        core.run(form(bad))
    with pytest.raises(InputError, match="at most 50"):
        core.run(form(sales(tmp_path), top="500"))
    with pytest.raises(InputError, match="No sales"):
        core.run(form(sales(tmp_path), start="01-01-2027"))
    with pytest.raises(InputError, match="Excel file"):
        core.run(form(tmp_path / "sales.xlsx"))
    assert app.SPEC["tagline"] == "Charts from sales CSV"


def test_an_unquoted_grouped_amount_is_refused_not_misread(tmp_path):
    # "8,400" typed without quotes is split by the comma into 8 and 400: refused, never read as Rs 8
    p = sales(tmp_path, "Date,Item,Amount\n01-12-2026,Ghee 5kg,8,400\n02-12-2026,Tea,450\n")
    with pytest.raises(InputError, match='Row 2 of sales.csv has 4 values .* in quotes \\("8,400"\\)'):
        core.run(form(p, save=False))
    p = sales(tmp_path, 'Date;Item;Amount\n01-12-2026;Ghee 5kg;8,400\n02-12-2026;Tea;"1,25,000"\n')   # Excel with ;
    r = core.run(form(p, save=False))
    assert dict(r.items)["Net sales"] == "Rs 133,400" and dict(r.items)["Average sale"] == "Rs 66,700"


def test_a_file_that_appears_meanwhile_is_never_replaced(tmp_path, monkeypatch):
    p = sales(tmp_path)
    out = tmp_path / "sales dashboard.html"
    real = core.move_no_replace

    def racing(tmp, dest):
        dest.write_text("their page", encoding="utf-8")
        return real(tmp, dest)

    monkeypatch.setattr(core, "move_no_replace", racing)
    with pytest.raises(InputError, match="appeared while the dashboard was being saved"):
        core.run(form(p))
    assert out.read_text(encoding="utf-8") == "their page"
    assert sorted(x.name for x in tmp_path.iterdir()) == ["sales dashboard.html", "sales.csv"]
