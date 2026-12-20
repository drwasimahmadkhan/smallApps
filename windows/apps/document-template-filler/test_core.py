import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
CT = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
      '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="xml" ContentType="application/xml"/>'
      '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
      '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
      '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
      '</Types>')


def para(*runs: str, style: str = "") -> str:
    """A paragraph whose text is split over runs, as Word stores it after edits (bold on odd runs)."""
    from xml.sax.saxutils import escape

    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    body = "".join(f'<w:r>{"<w:rPr><w:b/></w:rPr>" if i % 2 else ""}<w:t xml:space="preserve">{escape(r)}</w:t></w:r>'
                   for i, r in enumerate(runs))
    return f"<w:p>{ppr}{body}</w:p>"


def make_docx(path: Path, paragraphs: list[str], header: str = "") -> Path:
    """Tests only: a small .docx with the parts Word writes (document, header, styles, content types)."""
    import zipfile

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CT)
        z.writestr("_rels/.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                   'officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document {W} '
                   'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
                   'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" mc:Ignorable="w14">'
                   f'<w:body>{"".join(paragraphs)}<w:sectPr/></w:body></w:document>')
        z.writestr("word/header1.xml", f'<w:hdr {W}>{header or para("")}</w:hdr>')
        z.writestr("word/styles.xml", f'<w:styles {W}/>')
    return path


def template(tmp_path):
    return make_docx(tmp_path / "Fee letter.docx", [
        para("Dear ", "{{Na", "me}},"),                                   # split over runs, as Word does
        para("Your fee of Rs {{ Amount }} is due on {{Due Date}}."),
        para("Class: {{class}}"),                                        # any case matches
    ], header=para("Ref: {{Name}}"))


def base(tpl, **kw):
    v = {"template": str(tpl), "sheet": "", "values": "", "syntax": "{{Name}}", "name_col": "", "leave_unknown": False, "out": ""}
    v.update(kw)
    return v


def doc_xml(path: Path, part="word/document.xml") -> str:
    with zipfile.ZipFile(path) as z:
        return z.read(part).decode("utf-8")


def test_split_placeholder_filled_and_layout_kept():
    xml = ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           '<w:p><w:r><w:t>Dear {{Na</w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t>me}}</w:t></w:r>'
           '<w:r><w:t xml:space="preserve">, thanks</w:t></w:r></w:p></w:body></w:document>')
    new, n = core.edit_xml(xml, core.make_finder("{{Name}}", {"name": "Ali & Sons"}))
    assert n == 1
    # the name goes into the first run (its formatting); the bold run is emptied; & is escaped for XML
    assert "<w:t>Dear Ali &amp; Sons</w:t>" in new and "<w:b/></w:rPr><w:t></w:t>" in new
    assert ", thanks" in new
    ET.fromstring(new)  # still well-formed
    new, _ = core.edit_xml(xml, core.make_finder("{{Name}}", {"name": "Ali\x0b\x0cKhan"}))  # stray control characters
    assert "Dear AliKhan" in new and ET.fromstring(new) is not None


def test_sheet_makes_one_document_per_row(tmp_path):
    tpl = template(tmp_path)
    sheet = tmp_path / "fees.csv"
    sheet.write_text("Name,Amount,Due Date,Class\nAli Khan,\"12,500\",10-01-2026,7-B\nSara <Ahmed>,9000,15-01-2026,8-A\n"
                     ",,,\n", encoding="utf-8")
    r = app.compute(base(tpl, sheet=str(sheet)))
    out = tmp_path / "Fee letter filled"
    assert sorted(p.name for p in out.iterdir()) == ["Fee letter - Ali Khan.docx", "Fee letter - Sara Ahmed.docx"]
    assert [row[2] for row in r.rows] == [5, 5]  # Name, Amount, Due Date, class in the body + Name in the header
    text = core.docx_text(out / "Fee letter - Ali Khan.docx")
    assert "Dear Ali Khan," in text and "Rs 12,500 is due on 10-01-2026." in text and "Class: 7-B" in text
    assert "Ref: Ali Khan" in text and "{{" not in text
    xml = doc_xml(out / "Fee letter - Sara Ahmed.docx")
    assert "Sara &lt;Ahmed&gt;" in xml and 'mc:Ignorable="w14"' in xml
    ET.fromstring(xml)
    # nothing but the text changed: the XML without its text pieces is identical to the template's
    strip = lambda x: re.sub(r"<w:t[^>]*>[^<]*</w:t>", "", x)  # noqa: E731
    assert strip(xml) == strip(doc_xml(tpl))
    with zipfile.ZipFile(tpl) as a, zipfile.ZipFile(out / "Fee letter - Ali Khan.docx") as b:
        assert a.namelist() == b.namelist() and a.read("word/styles.xml") == b.read("word/styles.xml")


def test_typed_values_line_breaks_and_spaces(tmp_path):
    tpl = make_docx(tmp_path / "addr.docx", [para("To:{{Address}}")])
    r = app.compute(base(tpl, values="Address =  House 5\\nLahore", out=str(tmp_path)))
    assert r.rows[0][1] == "addr filled.docx"
    xml = doc_xml(tmp_path / "addr filled.docx")
    # the leading space is kept and the new line becomes a Word line break inside the same run
    assert '<w:t xml:space="preserve">To: House 5</w:t><w:br/><w:t xml:space="preserve">Lahore</w:t>' in xml


def test_unknown_placeholders_and_other_styles(tmp_path):
    tpl = make_docx(tmp_path / "t.docx", [para("Hi <<Name>>, see [Ref] and «City» on <<Date>>")])
    with pytest.raises(InputError, match="has Date but there is no value"):
        app.compute(base(tpl, syntax="<<Name>>", values="Name = Bilal"))
    r = app.compute(base(tpl, syntax="<<Name>>", values="Name = Bilal", leave_unknown=True))
    assert "Left unfilled (no value): Date" in r.note
    assert "Hi Bilal, see [Ref] and «City» on <<Date>>" in core.docx_text(Path(dict(r.items)["Saved in"]) / "t filled.docx")
    assert core.placeholders(tpl, "«Name»") == ["City"] and core.placeholders(tpl, "[Name]") == ["Ref"]


def test_bad_inputs_are_refused(tmp_path):
    tpl = template(tmp_path)
    with pytest.raises(InputError, match="Choose the Word template"):
        app.compute(base(""))
    (tmp_path / "old.doc").write_bytes(b"\xd0\xcf\x11\xe0")
    with pytest.raises(InputError, match="save it as .docx"):
        app.compute(base(tmp_path / "old.doc", values="a=b"))
    (tmp_path / "fake.docx").write_text("not a zip")
    with pytest.raises(InputError, match="not a Word .docx file"):
        app.compute(base(tmp_path / "fake.docx", values="a=b"))
    with pytest.raises(InputError, match="not a value"):
        app.compute(base(tpl, values="Name Ali Khan"))
    with pytest.raises(InputError, match="either a sheet or typed values"):
        app.compute(base(tpl, values="Name=Ali", sheet=str(tmp_path / "x.csv")))
    with pytest.raises(InputError, match="No <<Name>> placeholders"):
        app.compute(base(tpl, syntax="<<Name>>", values="Name=Ali"))
    with pytest.raises(InputError, match="Amount, Due Date, class"):
        app.compute(base(tpl, values="Name=Ali"))
    assert not (tmp_path / "Fee letter filled").exists()
