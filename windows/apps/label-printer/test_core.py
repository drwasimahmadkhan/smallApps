from pathlib import Path

import pytest
from pypdf import PdfReader

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
L7160 = app.SHEET_NAMES[0]


def base(tmp_path, **kw):
    v = {"addresses": "", "list_file": "", "columns": "", "sheet": L7160, "custom": "3, 7, 63.5, 38.1, 2.54, 0",
         "start": "1", "copies": "1", "size": "11", "first_bold": True, "outlines": False,
         "out": str(tmp_path / "labels.pdf")}
    v.update(kw)
    return v


def test_sheet_geometry_by_hand():
    spots = core.positions(core.SHEETS[L7160])
    # 3 x 63.5 + 2 x 2.54 = 195.58 mm wide, so (210 - 195.58) / 2 = 7.21 mm side margins;
    # 7 x 38.1 = 266.7 mm tall, so (297 - 266.7) / 2 = 15.15 mm top margin
    assert len(spots) == 21
    assert [round(c, 2) for c in spots[0]] == [7.21, 15.15]
    assert [round(c, 2) for c in spots[4]] == [73.25, 53.25]  # row 2, column 2: + 66.04 across, + 38.1 down
    letter = core.positions(core.SHEETS[app.SHEET_NAMES[5]])
    # Avery 5160 on 8.5 x 11 in: 3/16 in (4.76 mm) side margin, 1/2 in (12.7 mm) top margin
    assert [round(c, 2) for c in letter[0]] == [4.76, 12.7] and len(letter) == 30


def test_typed_addresses_and_partly_used_sheet(tmp_path):
    text = "\n\n".join(f"Customer {i}\nHouse {i}, Street 5\nLahore" for i in range(1, 26))
    r = app.compute(base(tmp_path, addresses=text, start="19"))
    items = dict(r.items)
    # labels 19-21 on page 1 (3), then 21 on page 2, then the 25th address alone on page 3
    assert items["Labels"] == "25" and items["Pages"] == "3"
    assert items["Empty labels on the last page"] == "20"
    assert r.rows[0][1:5] == ["Customer 1", 1, 7, 1]  # label 19 = row 7, column 1
    assert r.rows[3][1:5] == ["Customer 4", 2, 1, 1]
    reader = PdfReader(str(tmp_path / "labels.pdf"))
    assert len(reader.pages) == 3
    t = reader.pages[0].extract_text()
    assert "House 2, Street 5" in t and "Customer 4" not in t
    assert round(float(reader.pages[0].mediabox.width), 1) == 595.3  # A4 width 210 mm in points


def test_list_file_columns_copies_and_joined_line(tmp_path):
    csv = tmp_path / "customers.csv"
    csv.write_text("Name,Address,City,Postcode,Phone\nAyesha Bibi,12-B Gulberg III,Lahore,54660,\n"
                   ",,,,\nUsman Tariq,House 7 F-8/3,Islamabad,44000,0300-1112223\n", encoding="utf-8")
    r = app.compute(base(tmp_path, list_file=str(csv), columns="Name, Address, City + Postcode, Phone",
                         copies="2", out=""))
    assert [row[1] for row in r.rows] == ["Ayesha Bibi", "Ayesha Bibi", "Usman Tariq", "Usman Tariq"]
    t = PdfReader(str(tmp_path / "labels.pdf")).pages[0].extract_text()
    assert "Lahore 54660" in t and "0300-1112223" in t
    lines = core.addresses_from_table(["Name", "Address", "City", "Postcode", "Phone"],
                                      [["Ayesha Bibi", "12-B Gulberg III", "Lahore", "54660", ""]], "Name, Address, City + Postcode, Phone")
    assert lines == [["Ayesha Bibi", "12-B Gulberg III", "Lahore 54660"]]  # blank phone line left out


def test_long_text_shrinks_and_outlines(tmp_path):
    long = "Very Long Company Name Private Limited Head Office Accounts Department"
    r = app.compute(base(tmp_path, addresses=f"{long}\nPlot 1\nKarachi\n\nShort\nKarachi", outlines=True,
                         sheet=app.SHEET_NAMES[4]))
    assert r.rows[0][5] in ("smaller text", "shortened to fit") and r.rows[1][5] == ""
    page = next(iter(PdfReader(str(tmp_path / "labels.pdf")).pages[0].images)).image
    # L7651: 5 x 38.1 + 4 x 2.5 = 200.5 mm, left margin 4.75 mm = 56 px at 300 dpi; top 10.7 mm = 126 px.
    # The outline of label 1 runs down its left edge, so (56, 126 + 125) is grey; the page margin to its left is white.
    # (A point inside the label can hold text, and where the text falls depends on the installed font.)
    assert page.getpixel((56, 251))[0] < 230 and page.getpixel((48, 251)) == (255, 255, 255)


def test_custom_sheet(tmp_path):
    sheet = core.parse_custom("2; 5; 90 50 5 2")
    # 2 x 90 + 5 = 185 mm wide -> (210 - 185) / 2 = 12.5 mm; 5 x 50 + 4 x 2 = 258 mm tall -> 19.5 mm
    assert [round(c, 2) for c in core.positions(sheet)[1]] == [107.5, 19.5]
    r = app.compute(base(tmp_path, addresses="A\nB", sheet=app.SHEET_NAMES[-1], custom="2, 5, 90, 50, 5, 2"))
    assert dict(r.items)["Empty labels on the last page"] == "9"


def test_bad_inputs_are_refused(tmp_path):
    with pytest.raises(InputError, match="No addresses found"):
        app.compute(base(tmp_path, addresses=" \n\n "))
    with pytest.raises(InputError, match="at most 21"):
        app.compute(base(tmp_path, addresses="A", start="22"))
    with pytest.raises(InputError, match="whole number"):
        app.compute(base(tmp_path, addresses="A", copies="1.5"))
    with pytest.raises(InputError, match="do not fit"):
        app.compute(base(tmp_path, addresses="A", sheet=app.SHEET_NAMES[-1], custom="4, 7, 63.5, 38.1, 2, 0"))
    with pytest.raises(InputError, match="6 numbers"):
        app.compute(base(tmp_path, addresses="A", sheet=app.SHEET_NAMES[-1], custom="3 x 7"))
    with pytest.raises(InputError, match="at most 8"):
        app.compute(base(tmp_path, addresses="\n".join("line" for _ in range(9))))
    with pytest.raises(InputError, match="Choose where to save"):
        app.compute(base(tmp_path, addresses="A", out=""))
    csv = tmp_path / "c.csv"
    csv.write_text("Name,City\nAli,Multan\n", encoding="utf-8")
    with pytest.raises(InputError, match='No column named "Postcode"'):
        app.compute(base(tmp_path, list_file=str(csv), columns="Name, City + Postcode"))
    assert not (tmp_path / "labels.pdf").exists()
