from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)
STAFF = ("Name | Designation | Basic | House rent allowance | Absent days | Overtime hours | Advance | Income tax\n"
         "Ali Raza | Salesman | 40,000 | 5,000 | 2 | 10 | 3,000 | 0\n"
         "Sana Bibi | Cashier | 31000 | 0 | 0 | 0 | 0 | 500\n"
         "Kamran\tHelper\t37000\t\t0.5\t4\t\t\n")


def form(**kw):
    v = {"staff": STAFF, "staff_file": "", "month": "12-2026", "basis": "30 days", "hours": "8", "ot_rate": "2",
         "eobi": "0", "business": "Rehman Traders", "out": ""}
    v.update(kw)
    return v


def test_thirty_day_month_worked_by_hand():
    r = core.run(form(), TODAY)
    # Ali: 45,000 / 30 = 1,500 a day; 2 absent = 3,000; overtime 1,500 / 8 x 2 x 10 h = 3,750.
    # 45,000 - 3,000 + 3,750 = 45,750 earned; less 3,000 advance = 42,750.
    assert r.rows[0] == ["Ali Raza", "Salesman", "Rs 45,000", "2", "Rs 3,000", "10", "Rs 3,750", "Rs 45,750",
                         "Rs 3,000", "Rs 42,750"]
    # Sana: 31,000 less 500 tax. Kamran: 37,000 / 30 = 1,233.33 a day; half day = 616.67 -> 617;
    # 4 h overtime = 1,233.33 / 8 x 2 x 4 = 1,233.33 -> 1,233; 37,000 - 617 + 1,233 = 37,616.
    assert r.rows[1][-1] == "Rs 30,500"
    assert r.rows[2][4] == "Rs 617" and r.rows[2][6] == "Rs 1,233" and r.rows[2][-1] == "Rs 37,616"
    items = dict(r.items)
    assert items["Net salaries to pay"] == "Rs 110,866"
    assert items["Pay earned (after absents and overtime)"] == "Rs 114,366"
    assert items["Deductions (advances, tax, EOBI...)"] == "Rs 3,500"
    assert items["In words"] == "One Lakh Ten Thousand Eight Hundred Sixty Six Rupees only"
    assert r.rows[-1][0] == "Total" and r.rows[-1][-1] == "Rs 110,866"


def test_day_basis_choices_and_eobi():
    # December 2026 has 31 days: 45,000 x 2 / 31 = 2,903.23 -> 2,903; overtime 45,000 / 31 / 8 x 2 x 10 = 3,629.03 -> 3,629.
    ali = core.run(form(basis=core.BASES[0]), TODAY).rows[0]
    assert ali[4] == "Rs 2,903" and ali[6] == "Rs 3,629" and ali[-1] == "Rs 42,726"
    # 26 working days: 45,000 / 26 = 1,730.77; x 2 = 3,461.54 -> 3,462; / 8 x 2 x 10 = 4,326.92 -> 4,327.
    ali = core.run(form(basis=core.BASES[2]), TODAY).rows[0]
    assert ali[4] == "Rs 3,462" and ali[6] == "Rs 4,327" and ali[-1] == "Rs 42,865"
    # February 2026 has 28 days: 45,000 x 2 / 28 = 3,214.29 -> 3,214.
    assert core.run(form(basis=core.BASES[0], month="Feb 2026"), TODAY).rows[0][4] == "Rs 3,214"
    # EOBI 370 each comes off every net: Sana 31,000 - 500 - 370 = 30,130.
    assert core.run(form(eobi="370"), TODAY).rows[1][-1] == "Rs 30,130"


def test_slips_pdf_and_csv_file(tmp_path):
    staff = tmp_path / "staff.csv"
    staff.write_text("Name,Basic,Conveyance allowance,Loan\nAli Raza,40000,2500,1000\nSana Bibi,31000,,\n"
                     "Kamran,37000,,\n", encoding="utf-8")
    out = tmp_path / "slips.pdf"
    r = core.run(form(staff_file=str(staff), out=str(out)), TODAY)
    assert dict(r.items)["Net salaries to pay"] == "Rs 109,500"   # 42,500 - 1,000 + 31,000 + 37,000
    texts = pdf_texts(out)
    assert len(texts) == 2                    # three slips, two to a page
    assert "Salary slip - December 2026" in texts[0] and "Ali Raza" in texts[0] and "Sana Bibi" in texts[0]
    assert "Net pay: Rs 41,500" in texts[0] and "Conveyance allowance" in texts[0]
    assert "Kamran" in texts[1] and "Thirty Seven Thousand Rupees only" in texts[1]
    assert "3 slips saved" in r.note


def test_bad_input_is_refused(tmp_path):
    with pytest.raises(InputError, match="no \"Basic\" column"):
        core.run(form(staff="Name | Allowances\nAli | 500"), TODAY)
    with pytest.raises(InputError, match="does not know"):
        core.run(form(staff="Name | Basic | Bonsu\nAli | 500 | 5"), TODAY)
    with pytest.raises(InputError, match="line 2 of the staff list: Enter a valid number for Basic of Ali"):
        core.run(form(staff="Name | Basic\nAli | forty"), TODAY)
    with pytest.raises(InputError, match="more than the pay earned"):
        core.run(form(staff="Name | Basic | Advance\nAli | 20000 | 25000"), TODAY)
    with pytest.raises(InputError, match="listed twice"):
        core.run(form(staff="Name | Basic\nAli | 20000\nali  | 30000"), TODAY)
    with pytest.raises(InputError, match="at most 30"):
        core.run(form(staff="Name | Basic | Absent days\nAli | 20000 | 31"), TODAY)
    with pytest.raises(InputError, match="not a month"):
        core.run(form(month="13-2026"), TODAY)
    with pytest.raises(InputError, match="English letters"):
        core.run(form(staff="Name | Basic\nعلی | 20000", out=str(tmp_path / "s.pdf")), TODAY)
    assert not (tmp_path / "s.pdf").exists()


def test_zero_and_whole_list():
    r = core.run(form(staff="Name | Basic | Absent days\nAli | 30000 | 30"), TODAY)
    assert r.rows[0][-1] == "Rs 0"          # absent the whole 30-day basis: nothing earned, no error
    assert app.SPEC["tagline"] == "Staff salaries and slips"
