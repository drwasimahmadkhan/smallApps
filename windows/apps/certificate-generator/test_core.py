from pathlib import Path

import pytest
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


def base(tmp_path, **kw):
    v = {"names": "", "list_file": "", "name_col": "Name", "org": "Govt. High School, Lahore",
         "title": "Certificate of Achievement", "above": "This certificate is proudly presented to",
         "body": "for outstanding performance.", "date": "15 December 2025", "signers": "Principal, Class Teacher",
         "color": "#1F3A93", "background": "", "name_pos": "50", "mode": app.MODES[0], "out": str(tmp_path)}
    v.update(kw)
    return v


def texts(pdf: Path) -> list[str]:
    return [p.extract_text() for p in PdfReader(str(pdf)).pages]


def test_one_pdf_a_page_per_name(tmp_path):
    r = app.compute(base(tmp_path, names="1. Ali Khan\n\n2) Sara  Ahmed\nBilal"))
    pdf = tmp_path / "certificates.pdf"
    assert dict(r.items)["Certificates"] == "3"
    assert [row[1] for row in r.rows] == ["Ali Khan", "Sara Ahmed", "Bilal"]  # numbering and double spaces removed
    reader = PdfReader(str(pdf))
    assert len(reader.pages) == 3
    box = reader.pages[0].mediabox
    # A4 landscape: 297 mm x 210 mm = 841.89 x 595.28 points (1 mm = 72 / 25.4 pt)
    assert round(float(box.width), 1) == 841.9 and round(float(box.height), 1) == 595.3
    t = texts(pdf)
    assert "Sara Ahmed" in t[1] and "Ali Khan" not in t[1]
    assert "Principal" in t[0] and "Date: 15 December 2025" in t[0]


def test_page_drawing_border_and_name(tmp_path):
    # 297 mm at 200 dpi = 2338.6 -> 2339 px; 210 mm -> 1653.5 -> 1654 px
    assert core.page_pixels() == (2339, 1654)
    opts = {"org": "", "title": "", "above": "", "body": "", "date": "", "signers": [],
            "color": (200, 0, 0), "name_pos": 50}
    img, layer = core.draw_certificate({"name": "WWWWWWWW"}, opts)
    m1 = round(1654 * 0.035)  # outer border 58 px in from the edge
    assert img.getpixel((m1, 827)) == (200, 0, 0)
    assert img.getpixel((10, 10)) == (255, 255, 255)
    # the name sits on its baseline at 50% of the height = 827 px, so pixels just above it are dark
    row = [img.getpixel((x, 827 - 20)) for x in range(900, 1440)]
    assert any(sum(p) < 200 for p in row)
    assert layer[0][0] == "WWWWWWWW"


def test_excel_list_with_placeholders_and_dates(tmp_path):
    xlsx = make_xlsx(tmp_path / "winners.xlsx", [["Student Name", "Position", "Held on"],
                                                 ["Ayesha Siddiqui", "1st", 45641],
                                                 ["", "", ""],
                                                 ["Hamza Ali", "2nd", 45641]], date_cells=("C2", "C4"))
    r = app.compute(base(tmp_path, list_file=str(xlsx), name_col="student name", out="",
                         body="for securing {Position} position", date="{held on}"))
    assert [row[1] for row in r.rows] == ["Ayesha Siddiqui", "Hamza Ali"]  # blank row skipped
    t = texts(tmp_path / "certificates.pdf")
    assert "for securing 2nd position" in t[1]
    # Excel day 45641 counted from 30 Dec 1899 is 15 Dec 2024
    assert "Date: 15-12-2024" in t[0]


def test_separate_files_never_overwrite(tmp_path):
    csv = tmp_path / "list.csv"
    csv.write_bytes("Name;Class\nZoë Khan;7\nAli/Raza;8\nZoë Khan;9\n".encode("cp1252"))
    (tmp_path / "certificates").mkdir()
    r = app.compute(base(tmp_path, list_file=str(csv), mode=app.MODES[1], body="Class {class}"))
    out = Path(dict(r.items)["Saved as"])
    assert out.name == "certificates (2)"  # an existing folder is left alone
    assert sorted(p.name for p in out.iterdir()) == ["AliRaza.pdf", "Zoë Khan (2).pdf", "Zoë Khan.pdf"]
    assert "Class 9" in texts(out / "Zoë Khan (2).pdf")[0]
    assert "more than once" in r.note


def test_bad_inputs_are_refused(tmp_path):
    with pytest.raises(InputError, match="No names found"):
        app.compute(base(tmp_path, names="  \n "))
    with pytest.raises(InputError, match="either the typed names or a list file"):
        app.compute(base(tmp_path, names="Ali", list_file=str(tmp_path / "x.csv")))
    with pytest.raises(InputError, match="no such column"):
        app.compute(base(tmp_path, names="Ali", body="for {Position}"))
    with pytest.raises(InputError, match="not a colour"):
        app.compute(base(tmp_path, names="Ali", color="sky-ish"))
    with pytest.raises(InputError, match="at most 60"):
        app.compute(base(tmp_path, names="Ali", name_pos="95"))
    with pytest.raises(InputError, match="Shorten it"):
        app.compute(base(tmp_path, names="Ali", body="very long words " * 60))
    with pytest.raises(InputError, match="longer than 80"):
        app.compute(base(tmp_path, names="A" * 81))
    csv = tmp_path / "l.csv"
    csv.write_text("Student,Class\nAli,7\n", encoding="utf-8")
    with pytest.raises(InputError, match='No column named "Name"'):
        app.compute(base(tmp_path, list_file=str(csv)))
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute(base(tmp_path, names="Ali", out=""))
    with pytest.raises(InputError, match="old Excel"):
        (tmp_path / "old.xls").write_bytes(b"\xd0\xcf")
        app.compute(base(tmp_path, list_file=str(tmp_path / "old.xls")))
    assert not (tmp_path / "certificates.pdf").exists()  # nothing written when the input is wrong


def test_background_design_is_used(tmp_path):
    from PIL import Image

    bg = tmp_path / "design.png"
    Image.new("RGB", (600, 400), (250, 240, 200)).save(bg)
    app.compute(base(tmp_path, names="Ali", background=str(bg), org="", title="", above="", body="", date="", signers=""))
    page = PdfReader(str(tmp_path / "certificates.pdf")).pages[0]
    img = next(iter(page.images)).image
    assert img.size == (2339, 1654)
    # 600x400 (1.5:1) is a little wider than A4: 2339 / 1.5 = 1559 px of design, 47 px white above and below
    assert min(img.getpixel((1170, 20))[:3]) > 240
    r, g, b = img.getpixel((5, 100))[:3]  # the design's cream colour, no border drawn (JPEG, so nearly equal)
    assert abs(r - 250) < 6 and abs(g - 240) < 6 and abs(b - 200) < 6
    wide = tmp_path / "wide.png"
    Image.new("RGB", (1600, 900), (0, 0, 120)).save(wide)  # 16:9 is wider than A4 (1.41:1): bands above and below
    (tmp_path / "w").mkdir()
    app.compute(base(tmp_path, names="Ali", background=str(wide), org="", title="", above="", body="", date="",
                     signers="", out=str(tmp_path / "w")))
    img = next(iter(PdfReader(str(tmp_path / "w" / "certificates.pdf")).pages[0].images)).image
    # 2339 / (16/9) = 1316 px of design, centred: (1654 - 1316) / 2 = 169 px white at the top
    assert min(img.getpixel((1170, 60))[:3]) > 240 and img.getpixel((1170, 400))[2] > 90
    Image.new("RGB", (400, 600)).save(tmp_path / "tall.png")
    with pytest.raises(InputError, match="portrait"):
        app.compute(base(tmp_path, names="Ali", background=str(tmp_path / "tall.png")))
