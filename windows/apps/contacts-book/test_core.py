from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)


def form(path, **kw):
    v = {"book": str(path), "action": core.FIND, "find": "", "name": "", "phone": "", "phone2": "", "email": "",
         "address": "", "city": "", "group": "", "birthday": "", "note": "", "new_name": "", "days": "30", "vcf": ""}
    v.update(kw)
    return v


def contacts(tmp_path):
    p = tmp_path / "contacts.csv"
    for kw in (dict(name="Ahmed Raza", phone="+92 300 1234567", city="Lahore", group="Family", birthday="16-12-1990"),
               dict(name="Sana Malik", phone="0321 7654321", email="sana@example.com", group="Work",
                    birthday="29 Feb 2000", address="House 12, Street 4, Gulberg III"),
               dict(name="Bilal Plumber", phone="042-35761234", group="Services", birthday="1-1"),
               dict(name="Uncle Tariq", phone="+44 20 7946 0000", city="London", group="family", birthday="15-12")):
        core.run(form(p, action=core.ADD, **kw), TODAY)
    return p


def test_numbers_are_kept_one_way_and_matched():
    assert core.phone("+92 300 1234567") == "0300-1234567"
    assert core.phone("923001234567") == "0300-1234567" and core.phone("03001234567") == "0300-1234567"
    assert core.phone("+44 20 7946 0000") == "0044 20 7946 0000"  # a leading + would be a formula in Excel
    assert core.phone_key("0092 300 1234567") == core.phone_key("0300-1234567") == "03001234567"
    assert core.birthday("29 Feb 2000") == "29-Feb-2000" and core.birthday("1-1") == "01-Jan"
    # Excel writes 16-Dec-1990 back as 16-Dec-90; a two-digit year after this year is in the 1900s
    assert core.birthday("16-Dec-90", TODAY) == "16-Dec-1990" and core.birthday("5-6-05", TODAY) == "05-Jun-2005"
    for bad in ("call me", "12", "+92 abc"):
        with pytest.raises(InputError, match="not a phone number"):
            core.phone(bad)


def test_search_change_and_rename(tmp_path):
    p = contacts(tmp_path)
    lines = p.read_text(encoding="utf-8-sig").splitlines()
    assert lines[1] == "16-Dec-2026,Ahmed Raza,0300-1234567,,,,Lahore,Family,16-Dec-1990,,"
    assert lines[2].count('"House 12, Street 4, Gulberg III"') == 1
    r = core.run(form(p, find="+92 321 7654321"), TODAY)
    assert [row[0] for row in r.rows] == ["Sana Malik"]
    r = core.run(form(p, group="FAMILY"), TODAY)
    assert [row[0] for row in r.rows] == ["Ahmed Raza", "Uncle Tariq"]
    assert dict(r.items)["Groups"] == "Family (2), Services (1), Work (1)"
    # change: only the typed boxes change, '-' empties a box, the last row counts
    r = core.run(form(p, action=core.CHANGE, name="ahmed raza", email="ahmed@example.pk", city="-"), TODAY)
    assert r.items[0] == ("Done", "Row 6: Ahmed Raza changed.")
    assert r.rows == [["Ahmed Raza", "0300-1234567", "", "ahmed@example.pk", "", "Family", "16-Dec-1990", "", ""]]
    r = core.run(form(p, action=core.CHANGE, name="Bilal Plumber", new_name="Bilal (plumber)"), TODAY)
    assert r.items[0] == ("Done", "Rows 7 and 8: Bilal Plumber changed and renamed to Bilal (plumber).")
    names = [row[0] for row in core.run(form(p), TODAY).rows]
    assert names == ["Ahmed Raza", "Bilal (plumber)", "Sana Malik", "Uncle Tariq"]
    r = core.run(form(p, action=core.DELETE, name="uncle tariq"), TODAY)
    assert dict(core.run(form(p), TODAY).items)["Found"] == "3 of 3 contacts"
    assert p.read_text(encoding="utf-8-sig").splitlines()[-1].endswith(",Deleted")


def test_birthdays_worked_by_hand(tmp_path):
    r = core.run(form(contacts(tmp_path), action=core.BIRTHDAYS, days="80"), TODAY)
    # Ahmed 16 Dec 1990: today, turns 36. Bilal 1 Jan: 16 days. Sana 29 Feb 2000: 2027 is not a leap year, so
    # 28 Feb 2027 = 15 + 31 + 28 = 74 days, turns 27. Tariq's 15 Dec has just passed (364 days away).
    assert r.rows == [["16-Dec-2026", "Wednesday", "today", "Ahmed Raza", 36, "0300-1234567"],
                      ["01-Jan-2027", "Friday", "in 16 days", "Bilal Plumber", "", "042-35761234"],
                      ["28-Feb-2027", "Sunday", "in 74 days", "Sana Malik", 27, "0321-7654321"]]
    assert dict(r.items)["Today"] == "Ahmed Raza"


def test_vcard_export_never_overwrites(tmp_path):
    p = contacts(tmp_path)
    r = core.run(form(p, action=core.EXPORT, group="Family"), TODAY)
    out = tmp_path / "contacts.vcf"
    assert dict(r.items)["Exported"] == "2 contact(s)" and dict(r.items)["Saved as"] == str(out)
    cards = out.read_bytes().decode("utf-8")
    assert cards.startswith("BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Ahmed Raza\r\nN:Ahmed Raza;;;;\r\n"
                            "TEL;TYPE=CELL:0300-1234567\r\nADR;TYPE=HOME:;;;Lahore;;;\r\nBDAY:1990-12-16\r\n")
    assert "TEL;TYPE=CELL:+442079460000\r\n" in cards and "BDAY:--1215\r\n" in cards
    core.run(form(p, action=core.EXPORT), TODAY)
    assert (tmp_path / "contacts (2).vcf").read_text(encoding="utf-8").count("BEGIN:VCARD") == 4
    long = core.fold("NOTE:" + "x" * 100)
    assert long.split("\r\n ")[0] == "NOTE:" + "x" * 70 and len(long.split("\r\n ")[1]) == 30


def test_bad_input_is_refused_and_nothing_is_written(tmp_path):
    p = contacts(tmp_path)
    before = p.read_bytes()
    with pytest.raises(InputError, match="already saved for Ahmed Raza"):
        core.run(form(p, action=core.ADD, name="Someone", phone="0300 1234567"), TODAY)
    with pytest.raises(InputError, match="Sana Malik is already in the book"):
        core.run(form(p, action=core.ADD, name="SANA  MALIK", phone="0333-0000000"), TODAY)
    with pytest.raises(InputError, match="not an email"):
        core.run(form(p, action=core.ADD, name="Zara", email="zara@"), TODAY)
    with pytest.raises(InputError, match="not a date"):
        core.run(form(p, action=core.ADD, name="Zara", phone="0333-0000000", birthday="31-02"), TODAY)
    with pytest.raises(InputError, match="phone number, an email or an address"):
        core.run(form(p, action=core.ADD, name="Zara", city="Karachi"), TODAY)
    with pytest.raises(InputError, match="Did you mean Ahmed Raza"):
        core.run(form(p, action=core.CHANGE, name="Ahmad Raza", city="Multan"), TODAY)
    with pytest.raises(InputError, match="Nothing to change"):
        core.run(form(p, action=core.CHANGE, name="Ahmed Raza", city="Lahore"), TODAY)
    with pytest.raises(InputError, match="formula"):
        core.run(form(p, action=core.ADD, name="=HYPERLINK(1)", phone="0333-0000000"), TODAY)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.BIRTHDAYS, days="a month"), TODAY)
    assert p.read_bytes() == before
    q = tmp_path / "edited.csv"
    q.write_text("Changed,Name,Phone,Phone 2,Email,Address,City,Group,Birthday,Note,Status\n"
                 "16-12-2026,Ali,0300-1112223,,,,,,,,\n16-12-2026,Asad,+92 300 1112223,,,,,,,,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 3 of the book: 0300-1112223 is also the number of Ali"):
        core.run(form(q), TODAY)
    assert {i.id for i in app.SPEC["inputs"]} >= {"book", "action", "name", "phone", "vcf"}
    assert app.confirm(form(p, action=core.DELETE, name="Ali")) == "Delete Ali from the contacts book?"
