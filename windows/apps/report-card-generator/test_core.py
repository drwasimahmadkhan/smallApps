from decimal import Decimal
from pathlib import Path

import pytest
from pypdf import PdfReader

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

MARKS = """Roll No,Name,English,Maths,Urdu
1,Ali Raza,80,45,30
2,Sara Khan,90,85,77
3,Bilal Ahmed,70,A,60
4,Hina Noor,95,80,77
"""


def base(sheet, **kw):
    v = {"sheet": str(sheet), "name_col": "Name", "info_cols": "Roll No", "subjects": "", "totals": "100",
         "pass_pct": "33", "scale": core.DEFAULT_SCALE, "school": "Govt. Girls High School, Sialkot",
         "exam": "Annual Examination 2025", "signers": "Class Teacher, Principal", "color": "#1F3A93", "out": ""}
    v.update(kw)
    return v


def sheet(tmp_path, text=MARKS):
    p = tmp_path / f"marks{len(list(tmp_path.glob('*.csv')))}.csv"
    p.write_text(text, encoding="utf-8")
    return p


def test_results_worked_by_hand(tmp_path):
    r = app.compute(base(sheet(tmp_path)))
    rows = {row[1]: row for row in r.rows}
    # Ali: 80 + 45 + 30 = 155 / 300 = 51.666...% -> 51.67, grade C (50-59); Urdu 30 < 33 -> Fail
    assert rows["Ali Raza"][2:] == ["155 / 300", "51.67", "C", "Fail", "Urdu"]
    # Sara: 90 + 85 + 77 = 252 / 300 = 84.00% -> A1; Hina 95 + 80 + 77 = 252 too: both 1st, next is 3rd
    assert rows["Sara Khan"][2:6] == ["252 / 300", "84.00", "A1", "Pass"]
    assert [rows[n][0] for n in ("Sara Khan", "Hina Noor", "Ali Raza", "Bilal Ahmed")] == [1, 1, 3, 4]
    # Bilal: absent in Maths counts 0: 70 + 0 + 60 = 130 / 300 = 43.33% -> D, Fail
    assert rows["Bilal Ahmed"][2:] == ["130 / 300", "43.33", "D", "Fail", "Maths"]
    items = dict(r.items)
    assert items["Passed"] == "2 (50.0%)"
    assert items["Class average"] == "65.75%"  # (51.67 + 84 + 43.33 + 84) / 4
    assert items["Top score"] == "84.00%"


def test_report_card_pdf(tmp_path):
    app.compute(base(sheet(tmp_path)))
    reader = PdfReader(str(tmp_path / "report cards.pdf"))
    assert len(reader.pages) == 4
    t = reader.pages[0].extract_text()
    assert "Ali Raza" in t and "Govt. Girls High School, Sialkot" in t
    assert "51.67%" in t and "3rd of 4" in t and "Failed or absent in: Urdu" in t
    t = reader.pages[2].extract_text()
    assert "Absent" in t and "Sara" not in t
    assert round(float(reader.pages[0].mediabox.height), 1) == 841.9  # A4 297 mm in points


def test_student_columns_are_not_taken_as_subjects(tmp_path):
    text = "Sr No,Name,Father Name,Class,Roll No,Maths,Physics\n1,Ali,Raza,9-A,17,50,40\n"
    r = app.compute(base(sheet(tmp_path, text), info_cols=""))
    assert "Subjects: Maths, Physics." in r.note
    assert r.rows[0][2:4] == ["90 / 200", "45.00"]  # 50 + 40, not the roll number or serial number


def test_helpers_by_hand():
    assert core.pct(2, 3) == Decimal("66.67") and core.pct(1, 8) == Decimal("12.50")
    assert core.pct(0.5, 200) == Decimal("0.25")
    assert [core.ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 101, 111)] == \
        ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "101st", "111th"]
    scale = core.parse_scale(core.DEFAULT_SCALE)
    assert [core.grade(Decimal(p), scale) for p in ("80", "79.99", "33", "32.99", "0")] == ["A1", "A", "E", "F", "F"]


def test_per_subject_totals_half_marks_and_excel(tmp_path):
    from xml.sax.saxutils import escape
    import zipfile

    x = tmp_path / "m.xlsx"
    rows = [["Name", "Roll No", "English", "Islamiat"], ["Zainab", 7, 60.5, 40], ["Omar", 8, 15, 49]]
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    def cell(c, r, val):
        ref = f"{chr(65 + c)}{r}"
        if isinstance(val, str):
            return f'<c r="{ref}" t="inlineStr"><is><t>{escape(val)}</t></is></c>'
        return f'<c r="{ref}"><v>{val}</v></c>'
    data = "".join(f'<row r="{r}">' + "".join(cell(c, r, v) for c, v in enumerate(row)) + "</row>"
                   for r, row in enumerate(rows, 1))
    with zipfile.ZipFile(x, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
                   'relationships"><sheets><sheet name="S" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                   'relationships"><Relationship Id="rId1" Target="/xl/worksheets/s.xml" Type="ws"/></Relationships>')
        z.writestr("xl/worksheets/s.xml", f"<worksheet {ns}><sheetData>{data}</sheetData></worksheet>")
    r = app.compute(base(x, totals="75, Islamiat 50"))
    rows = {row[1]: row for row in r.rows}
    # Zainab: 60.5 + 40 = 100.5 of 75 + 50 = 125 -> 80.40% -> A1
    assert rows["Zainab"][2:6] == ["100.5 / 125", "80.40", "A1", "Pass"]
    # Omar: English 15 / 75 = 20% < 33 -> Fail; total 64 / 125 = 51.20% -> C
    assert rows["Omar"][2:] == ["64 / 125", "51.20", "C", "Fail", "English"]


def test_bad_inputs_are_refused(tmp_path):
    good = sheet(tmp_path)
    with pytest.raises(InputError, match="Maths mark for Ali Raza \\(row 2\\) must be at most 100"):
        app.compute(base(sheet(tmp_path, MARKS.replace("80,45,30", "80,145,30"))))
    with pytest.raises(InputError, match="is blank"):
        app.compute(base(sheet(tmp_path, MARKS.replace("80,45,30", "80,,30"))))
    with pytest.raises(InputError, match="valid number for Urdu mark"):
        app.compute(base(sheet(tmp_path, MARKS.replace("80,45,30", "80,45,thirty"))))
    with pytest.raises(InputError, match="no such subject"):
        app.compute(base(good, totals="100, Science 50"))
    with pytest.raises(InputError, match="highest to the lowest"):
        app.compute(base(good, scale="A 70, B 80"))
    with pytest.raises(InputError, match="at most 100"):
        app.compute(base(good, pass_pct="120"))
    with pytest.raises(InputError, match='No column named "Class"'):
        app.compute(base(good, info_cols="Roll No, Class"))
    with pytest.raises(InputError, match="marks but no name"):
        app.compute(base(sheet(tmp_path, MARKS + "9,,50,50,50\n")))
    with pytest.raises(InputError, match="greater than 0"):
        app.compute(base(good, totals="0"))
    assert not (tmp_path / "report cards.pdf").exists()
