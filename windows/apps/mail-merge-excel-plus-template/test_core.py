import re
import zipfile
from decimal import Decimal
from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
WP = 'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"'


def simple(instr, shown):
    return f'<w:fldSimple w:instr="{instr}"><w:r><w:rPr><w:b/></w:rPr><w:t>{shown}</w:t></w:r></w:fldSimple>'


def complex_field(instr, shown):
    return ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
            f'<w:r><w:instrText xml:space="preserve"> {instr} </w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
            f'<w:r><w:rPr><w:i/></w:rPr><w:t>{shown}</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>')


def make_docx(path, body, header=""):
    types = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/'
             'content-types"><Default Extension="xml" ContentType="application/xml"/>'
             '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
             'wordprocessingml.document.main+xml"/>'
             + ('<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.'
                'wordprocessingml.header+xml"/>' if header else "") + "</Types>")
    doc = (f'<?xml version="1.0" encoding="UTF-8"?><w:document {W} {WP}><w:body>{body}'
           '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr></w:body></w:document>')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("word/document.xml", doc)
        z.writestr("word/settings.xml", f'<w:settings {W}><w:mailMerge><w:mainDocumentType w:val="formLetters"/>'
                                        '</w:mailMerge><w:zoom w:percent="100"/></w:settings>')
        if header:
            z.writestr("word/header1.xml", f"<w:hdr {W}><w:p>{header}</w:p></w:hdr>")
    return path


def paragraphs(path, part="word/document.xml"):
    with zipfile.ZipFile(path) as z:
        xml = z.read(part).decode("utf-8")
    return xml, ["".join(re.findall(r"<w:t(?:\s[^>]*)?>([^<]*)</w:t>", p)) for p in re.findall(r"<w:p>.*?</w:p>|<w:p>", xml)]


SHEET = ("Name,City,Fee Due,Due Date,Address\n"
         'Ali Khan,Lahore,15000,05-01-2027,"House 12\nModel Town"\n'
         "Sara Ahmed,Karachi,0,05-01-2027,Clifton\n"
         "bilal raza,Multan,7250.5,2027-01-10,\n")


def letter(tmp_path):
    body = ('<w:p><w:bookmarkStart w:id="0" w:name="Top"/><w:r><w:t xml:space="preserve">Dear </w:t></w:r>'
            + simple(" MERGEFIELD Name \\* MERGEFORMAT ", "«Name»")
            + '<w:r><w:t>,</w:t></w:r><w:bookmarkEnd w:id="0"/></w:p>'
            '<w:p><w:r><w:t xml:space="preserve">Your fee of </w:t></w:r>'
            + complex_field('MERGEFIELD "Fee Due" \\# "Rs #,##0"', "«Fee_Due»")
            + '<w:r><w:t xml:space="preserve"> is due on </w:t></w:r>'
            + complex_field('MERGEFIELD Due_Date \\@ "d MMMM yyyy"', "«Due_Date»")
            + '<w:r><w:t>.</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Branch: {{Ci</w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t>ty \\* Upper}}</w:t></w:r>'
            '<w:r><w:t>{{Address \\b " - "}}</w:t></w:r></w:p>'
            '<w:p><w:r><w:drawing><wp:inline><wp:docPr id="1" name="Logo"/></wp:inline></w:drawing></w:r></w:p>')
    (tmp_path / "fees.csv").write_text(SHEET, encoding="utf-8")
    return make_docx(tmp_path / "Fee letter.docx", body)


def test_word_merge_fields_into_one_document(tmp_path):
    t = letter(tmp_path)
    r = core.run({"template": str(t), "sheet": str(tmp_path / "fees.csv"), "filter": "Fee Due > 0",
                  "mode": core.ONE, "name_col": "", "out": ""})
    out = tmp_path / "Fee letter - merged.docx"
    assert dict(r.items)["Letters made"] == "2" and dict(r.items)["Saved as"] == str(out)
    xml, paras = paragraphs(out)
    # row 2 (fee 0) is left out by the filter; 7250.5 rounds to Rs 7,251 with the #,##0 picture
    assert "Dear Ali Khan," in paras and "Dear bilal raza," in paras
    assert "Your fee of Rs 15,000 is due on 5 January 2027." in paras
    assert "Your fee of Rs 7,251 is due on 10 January 2027." in paras
    assert "Branch: LAHORE - House 12Model Town" in paras and "Branch: MULTAN" in paras  # \b only when not empty
    assert "<w:br/>" in xml  # the line break inside the Address cell is kept
    # the shown value keeps the field's formatting; the letters are split by a section break
    assert '<w:r><w:rPr><w:b/></w:rPr><w:t>Ali Khan</w:t></w:r>' in xml
    assert xml.count("<w:sectPr>") == 2 and xml.count("w:bookmarkStart") == 1
    ids = re.findall(r'<wp:docPr id="(\d+)"', xml)
    assert len(ids) == 2 and len(set(ids)) == 2  # picture ids must not repeat in one document
    with zipfile.ZipFile(out) as z:
        assert "mailMerge" not in z.read("word/settings.xml").decode()
    assert "Sara" not in xml and "fldChar" not in xml and "«" not in xml
    assert "Columns not used" not in r.note and "Only rows where Fee Due > 0" in r.note
    assert t.is_file() and len(list(tmp_path.iterdir())) == 3  # template, sheet, result: nothing else written


def test_one_file_per_row_and_text_template(tmp_path):
    t = make_docx(tmp_path / "Notice.docx", "<w:p>" + simple("MERGEFIELD City", "x") + "</w:p>",
                  header=simple("MERGEFIELD Name \\* Caps", "«Name»"))
    (tmp_path / "fees.csv").write_text(SHEET, encoding="utf-8")
    r = core.run({"template": str(t), "sheet": str(tmp_path / "fees.csv"), "filter": "City != Karachi",
                  "mode": core.EACH, "name_col": "Name", "out": ""})
    folder = tmp_path / "Notice - merged"
    assert sorted(p.name for p in folder.iterdir()) == ["001 Ali Khan.docx", "002 bilal raza.docx"]
    assert paragraphs(folder / "002 bilal raza.docx", "word/header1.xml")[1] == ["Bilal Raza"]  # \* Caps
    assert "Columns not used: Fee Due, Due Date, Address." in r.note
    # one document cannot hold a field in a header (every page would show the first row)
    with pytest.raises(InputError, match="header, footer"):
        core.run({"template": str(t), "sheet": str(tmp_path / "fees.csv"), "filter": "", "mode": core.ONE,
                  "name_col": "", "out": ""})
    # a .txt template: messages to copy, one after another
    (tmp_path / "sms.txt").write_text("AoA {{Name}}, Rs {{Fee Due \\# \"#,##0.00\"}} due by {{Due Date \\@ "
                                      "\"dd MMM\"}}. #{{MERGEREC}}", encoding="utf-8")
    core.run({"template": str(tmp_path / "sms.txt"), "sheet": str(tmp_path / "fees.csv"), "filter": "",
              "mode": core.ONE, "name_col": "", "out": str(tmp_path)})
    text = (tmp_path / "sms - merged.txt").read_text(encoding="utf-8-sig").splitlines()
    assert text[0] == "AoA Ali Khan, Rs 15,000.00 due by 05 Jan. #1"
    assert text[2].startswith("AoA Sara Ahmed, Rs 0.00 ")  # 3 messages, no filter
    assert text[4] == "AoA bilal raza, Rs 7,250.50 due by 10 Jan. #3" and text[1] == core.SEPARATOR
    # running again never replaces the first result
    core.run({"template": str(tmp_path / "sms.txt"), "sheet": str(tmp_path / "fees.csv"), "filter": "",
              "mode": core.ONE, "name_col": "", "out": str(tmp_path)})
    assert (tmp_path / "sms - merged (2).txt").is_file()


def test_number_and_date_pictures_worked_by_hand():
    assert core.format_number(Decimal("1234.5"), "#,##0.00") == "1,234.50"
    assert core.format_number(Decimal("2.5"), "0") == "3"            # half rounds up, as in Word
    assert core.format_number(Decimal("-1500"), "Rs #,##0 /-") == "Rs -1,500 /-"
    assert core.format_number(Decimal("7"), "000") == "007"
    assert core.format_date(date(2027, 1, 5), "dddd, d MMMM yyyy") == "Tuesday, 5 January 2027"
    assert core.format_date(date(2027, 1, 5), "dd/MM/yy") == "05/01/27"
    assert core.parse_date("03/04/2027") == date(2027, 4, 3)          # day first
    assert core.apply_switches("", [("b", "Dear "), ("*", "Upper")]) == ("", None)
    assert core.apply_switches("ali KHAN", [("*", "Caps"), ("f", ",")]) == ("Ali Khan,", None)
    assert core.apply_switches("n/a", [("#", "#,##0")]) == ("n/a", '"n/a" is not a number')


def test_refusals(tmp_path):
    (tmp_path / "fees.csv").write_text(SHEET, encoding="utf-8")
    sheet = str(tmp_path / "fees.csv")

    def go(t, **kw):
        v = {"template": str(t), "sheet": sheet, "filter": "", "mode": core.ONE, "name_col": "", "out": ""}
        v.update(kw)
        return core.run(v)
    t = make_docx(tmp_path / "a.docx", "<w:p>" + simple("MERGEFIELD Phone", "«Phone»") + "</w:p>")
    with pytest.raises(InputError, match="Phone but the sheet has no such column"):
        go(t)
    t = make_docx(tmp_path / "b.docx", "<w:p>" + complex_field('IF {MERGEFIELD City} = "Lahore" "x" "y"', "x")
                  + "</w:p>")
    with pytest.raises(InputError, match="IF field"):
        go(t)
    t = make_docx(tmp_path / "c.docx", "<w:p><w:r><w:t>No fields here</w:t></w:r></w:p>")
    with pytest.raises(InputError, match="No merge fields"):
        go(t)
    (tmp_path / "old.doc").write_bytes(b"\xd0\xcf\x11\xe0")
    with pytest.raises(InputError, match="old Word .doc"):
        go(tmp_path / "old.doc")
    t = letter(tmp_path)
    with pytest.raises(InputError, match="No column named \"Town\""):
        go(t, filter="Town = Lahore")
    with pytest.raises(InputError, match="not a number"):
        go(t, filter="Fee Due > lots")
    with pytest.raises(InputError, match="No rows match"):
        go(t, filter="City = Quetta")
    assert not list(tmp_path.glob("*merged*"))
