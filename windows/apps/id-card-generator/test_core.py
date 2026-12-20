from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def make_xlsx(path: Path, rows: list[list], date_cells: tuple = ()) -> Path:
    """Tests only: a minimal .xlsx as Excel writes it (shared strings, numbers, a date-formatted cell)."""
    import zipfile
    from xml.sax.saxutils import escape

    shared: list[str] = []
    xml_rows = []
    for r, row in enumerate(rows, 1):
        cells = []
        for c, val in enumerate(row):
            ref = chr(65 + c) + str(r)
            if isinstance(val, (int, float)):
                style = ' s="1"' if ref in date_cells else ""
                cells.append(f'<c r="{ref}"{style}><v>{val}</v></c>')
            else:
                shared.append(str(val))
                cells.append(f'<c r="{ref}" t="s"><v>{len(shared) - 1}</v></c>')
        xml_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/workbook.xml", f'<workbook {ns} {rel}><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/sharedStrings.xml", f'<sst {ns}>' + "".join(f"<si><t>{escape(s)}</t></si>" for s in shared) + "</sst>")
        z.writestr("xl/styles.xml", f'<styleSheet {ns}><cellXfs count="2"><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {ns}><sheetData>{"".join(xml_rows)}</sheetData></worksheet>')
    return path


def base(sheet, **kw):
    v = {"sheet": str(sheet), "photos": "", "org": "Allama Iqbal Public School", "title": "STUDENT ID CARD",
         "name_col": "Name", "id_col": "Roll No", "id_label": "Roll No", "fields": "Class, Blood Group",
         "photo_col": "Photo", "footer": "Valid till 31-03-2026", "color": "#0B5345",
         "orientation": core.ORIENTATIONS[0], "out": ""}
    v.update(kw)
    return v


def setup(tmp_path, n=12):
    lines = ["Name,Roll No,Class,Blood Group,Photo"]
    lines += [f"Student {i},{100 + i},7-B,B+,s{i}" for i in range(1, n + 1)]
    lines[1] = "Ali Raza,101,7-B,O+,ali"
    lines[2] = "Sara Khan,102,7-B,A-,SARA.JPG"
    sheet = tmp_path / "class.csv"
    sheet.write_text("\n".join(lines) + "\n", encoding="utf-8")
    photos = tmp_path / "photos"
    photos.mkdir()
    Image.new("RGB", (350, 450), (220, 20, 20)).save(photos / "ali.jpg")
    Image.new("RGB", (350, 450), (20, 20, 220)).save(photos / "sara.jpg")
    (photos / "s3.jpg").write_bytes(b"not a picture")
    return sheet, photos


def test_card_positions_on_a4_by_hand():
    (w, h), spots = core.sheet_grid(core.ORIENTATIONS[0])
    # 2 x 85.6 mm + 5 mm gap = 176.2 mm, so (210 - 176.2) / 2 = 16.9 mm each side;
    # 5 x 54 mm + 4 x 2 mm = 278 mm, so (297 - 278) / 2 = 9.5 mm top and bottom
    assert (w, h) == (85.6, 54.0) and len(spots) == 10
    assert [round(c, 2) for c in spots[0]] == [16.9, 9.5]
    assert [round(c, 2) for c in spots[1]] == [107.5, 9.5]
    assert [round(c, 2) for c in spots[9]] == [107.5, 233.5]  # 9.5 + 4 x (54 + 2)
    (w, h), spots = core.sheet_grid(core.ORIENTATIONS[1])
    # 3 x 54 + 2 x 4 = 170 -> 20 mm margins; 3 x 85.6 + 2 x 4 = 264.8 -> 16.1 mm
    assert (w, h) == (54.0, 85.6) and len(spots) == 9
    assert [round(c, 2) for c in spots[0]] == [20.0, 16.1]


def test_twelve_cards_on_two_pages_with_photos(tmp_path):
    sheet, photos = setup(tmp_path)
    r = app.compute(base(sheet, photos=str(photos)))
    items = dict(r.items)
    assert items["Cards"] == "12" and items["Pages"] == "2"
    assert r.rows[0][3] == "photo" and r.rows[1][3] == "photo"  # 'ali' without extension, 'SARA.JPG' any case
    assert r.rows[2][3] == "photo unreadable" and r.rows[3][3] == "no photo found"
    assert items["Without photo"] == "10"
    assert [r.rows[9][4], r.rows[10][4]] == [1, 2]
    reader = PdfReader(str(tmp_path / "ID cards.pdf"))
    assert len(reader.pages) == 2
    t1, t2 = reader.pages[0].extract_text(), reader.pages[1].extract_text()
    assert "Roll No: 101" in t1 and "Blood Group: A-" in t1 and "Allama Iqbal Public School" in t1
    assert "Student 11" in t2 and "Student 11" not in t1


def test_photo_and_band_pixels(tmp_path):
    sheet, photos = setup(tmp_path, n=2)
    app.compute(base(sheet, photos=str(photos)))
    page = next(iter(PdfReader(str(tmp_path / "ID cards.pdf")).pages[0].images)).image
    assert page.size == (2480, 3508)  # A4 at 300 dpi
    # card 1 starts at 16.9 mm, 9.5 mm = (200, 112) px. Its photo box is 273 x 341 px at (40, 178) inside the card,
    # so the middle of Ali's red photo is near (200 + 40 + 136, 112 + 178 + 170) = (376, 460)
    r, g, b = page.getpixel((376, 460))
    assert r > 180 and g < 70 and b < 70
    r, g, b = page.getpixel((200 + 20, 112 + 10))  # the coloured band #0B5345 = (11, 83, 69)
    assert abs(r - 11) < 15 and abs(g - 83) < 15 and abs(b - 69) < 15


def test_excel_sheet_photos_matched_by_id_portrait(tmp_path):
    xlsx = make_xlsx(tmp_path / "staff.xlsx", [["Name", "Emp ID", "Designation"],
                                               ["Nadia Perveen", 5501, "Accountant"],
                                               ["", "", ""], ["Imran Shah", 5502, "Driver"]])
    photos = tmp_path / "p"
    photos.mkdir()
    Image.new("RGB", (300, 400), "green").save(photos / "5501.png")
    r = app.compute(base(xlsx, photos=str(photos), id_col="Emp ID", id_label="Emp No", fields="designation",
                         title="STAFF CARD", footer="", orientation=core.ORIENTATIONS[1]))
    assert [(row[1], row[2], row[3]) for row in r.rows] == [("Nadia Perveen", "5501", "photo"),
                                                           ("Imran Shah", "5502", "no photo found")]
    t = PdfReader(str(tmp_path / "ID cards.pdf")).pages[0].extract_text()
    assert "Emp No: 5501" in t and "Designation: Driver" in t
    assert "no photo column" in r.note.lower()


def test_long_text_is_shortened_not_overflowing(tmp_path):
    sheet = tmp_path / "s.csv"
    sheet.write_text("Name,Roll No\n" + "Muhammad " * 12 + ",1\n", encoding="utf-8")
    r = app.compute(base(sheet, fields=""))
    assert "text shortened" in r.rows[0][3]


def test_bad_inputs_are_refused(tmp_path):
    sheet, photos = setup(tmp_path, n=2)
    with pytest.raises(InputError, match="organisation"):
        app.compute(base(sheet, org="  "))
    with pytest.raises(InputError, match='No column named "Phone"'):
        app.compute(base(sheet, fields="Class, Phone"))
    with pytest.raises(InputError, match="at most 5"):
        app.compute(base(sheet, fields="a,b,c,d,e,f"))
    with pytest.raises(InputError, match='No column named "Reg No"'):
        app.compute(base(sheet, id_col="Reg No"))
    with pytest.raises(InputError, match="Photo folder not found"):
        app.compute(base(sheet, photos=str(tmp_path / "nope")))
    with pytest.raises(InputError, match="no such column"):
        app.compute(base(sheet, footer="Valid till {Expiry}"))
    with pytest.raises(InputError, match="Choose the sheet"):
        app.compute(base(""))
    empty = tmp_path / "e.csv"
    empty.write_text("Name,Roll No\n,5\n", encoding="utf-8")
    with pytest.raises(InputError, match="no rows with a name"):
        app.compute(base(empty, fields=""))
    assert not (tmp_path / "ID cards.pdf").exists()
