from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)
BOOK = """Changed,Code,Name,Phone,Email,City,Address,Type,NTN / CNIC,Credit limit,Note,Status
01-Dec-2026,C-0001,Al-Noor Builders,0300-1234567,info@alnoor.pk,Lahore,Gulberg III,Wholesale,1234567-8,500000,,
02-Dec-2026,C-0002,Sara Khan,0321-7654321,,Karachi,,Retail,,,,
03-Dec-2026,C-0003,Bilal Electric,042-35761234,,Lahore,Hall Road,Wholesale,,,pays late,
10-Dec-2026,C-0002,Sara Khan,0321-7654321,sara@mail.com,Karachi,Clifton,Retail,,,,
"""


def book(tmp_path, body=BOOK):
    p = tmp_path / "customers.csv"
    p.write_text(body, encoding="utf-8")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.SEARCH, "find": "", "code": "", "name": "", "phone": "", "email": "",
         "city": "", "address": "", "type": core.ANY, "tax_id": "", "limit": "", "note": "", "inactive": False,
         "allow_same_name": False, "out": ""}
    v.update(kw)
    return v


def test_search_by_words_numbers_and_filters(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p), TODAY)
    assert [row[0] for row in r.rows] == ["C-0001", "C-0003", "C-0002"]          # sorted by name
    items = dict(r.items)
    assert items["Active customers"] == "3" and items["By type"] == "Retail 1, Wholesale 2"
    # The last row of C-0002 counts, and "since" is its first row.
    sara = core.run(form(p, find="clifton"), TODAY).rows
    assert sara == [["C-0002", "Sara Khan", "0321-7654321", "Karachi", "Retail", "", "", "02-Dec-2026", "", "Active"]]
    # A number typed another way: +92 300 1234567 is 0300-1234567.
    assert core.run(form(p, find="+923001234567"), TODAY).rows[0][1] == "Al-Noor Builders"
    assert [x[0] for x in core.run(form(p, find="lahore", type="Wholesale"), TODAY).rows] == ["C-0001", "C-0003"]
    assert core.run(form(p, find="lahore late"), TODAY).rows[0][0] == "C-0003"
    assert core.run(form(p, city="karachi", type="Wholesale"), TODAY).rows == []


def test_add_change_and_inactive(tmp_path):
    p = tmp_path / "new.csv"
    r = core.run(form(p, action=core.ADD, name="Hina Stores", phone="+92 333 1112223", city="Multan",
                      type="retail", tax_id="3520212345671", limit="25,000"), TODAY)
    assert dict(r.items)["Done"] == "Row 2: Hina Stores added as C-0001."
    assert r.rows[0][:7] == ["C-0001", "Hina Stores", "0333-1112223", "Multan", "Retail", "35202-1234567-1", "Rs 25,000"]
    r = core.run(form(p, action=core.CHANGE, code="c-0001", city="Lahore", tax_id="-"), TODAY)
    assert r.rows[0][3] == "Lahore" and r.rows[0][5] == "" and r.rows[0][2] == "0333-1112223"
    r = core.run(form(p, action=core.INACTIVE, code="C-1"), TODAY)
    assert r.rows[0][-1] == "Inactive"
    assert core.run(form(p), TODAY).rows == []                       # hidden unless asked
    assert len(core.run(form(p, inactive=True), TODAY).rows) == 1
    # Its number is free again for a new customer, who gets the next code.
    r = core.run(form(p, action=core.ADD, name="Hina Stores 2", phone="03331112223"), TODAY)
    assert "C-0002" in dict(r.items)["Done"]
    assert len(p.read_text(encoding="utf-8-sig").splitlines()) == 5   # header + 4 rows, none rewritten


def test_export_csv_and_vcard(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.EXPORT, find="lahore", out=str(tmp_path / "lahore.csv")), TODAY)
    lines = (tmp_path / "lahore.csv").read_text(encoding="utf-8-sig").splitlines()
    assert lines[0].startswith("Code,Name,Phone,City,Type") and len(lines) == 3
    assert "Al-Noor Builders" in lines[1] and lines[1].endswith("info@alnoor.pk,Gulberg III")
    assert dict(r.items)["Exported"] == "2 customers"
    core.run(form(p, action=core.EXPORT, find="sara", out=str(tmp_path / "sara.vcf")), TODAY)
    vcf = (tmp_path / "sara.vcf").read_bytes().decode("utf-8")
    assert vcf.startswith("BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Sara Khan\r\n")
    assert "TEL;TYPE=CELL:0321-7654321" in vcf and "ADR;TYPE=WORK:;;Clifton;Karachi;;;" in vcf
    core.run(form(p, action=core.EXPORT, find="lahore", out=str(tmp_path / "lahore.csv")), TODAY)
    assert (tmp_path / "lahore (2).csv").is_file()              # never over the first export


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="already the number of Al-Noor Builders"):
        core.run(form(p, action=core.ADD, name="New Co", phone="03001234567"), TODAY)
    with pytest.raises(InputError, match="already customer C-0003"):
        core.run(form(p, action=core.ADD, name="bilal electric", city="Lahore", phone="0301-1111111"), TODAY)
    with pytest.raises(InputError, match="not a phone number"):
        core.run(form(p, action=core.ADD, name="X", phone="call me"), TODAY)
    with pytest.raises(InputError, match="CNIC"):
        core.run(form(p, action=core.ADD, name="X", phone="0301-1111111", tax_id="12345"), TODAY)
    with pytest.raises(InputError, match="no customer C-0009"):
        core.run(form(p, action=core.CHANGE, code="C-9", city="Quetta"), TODAY)
    with pytest.raises(InputError, match="Nothing to change"):
        core.run(form(p, action=core.CHANGE, code="C-1", city="Lahore"), TODAY)
    with pytest.raises(InputError, match="cannot start with"):
        core.run(form(p, action=core.ADD, name="=HYPERLINK(1)", phone="0301-1111111"), TODAY)
    with pytest.raises(InputError, match="Row 2 of the book"):
        core.run(form(book(tmp_path, BOOK.replace("0300-1234567", "phone?"))), TODAY)
    assert app.SPEC["name"] == "Customer Database"
