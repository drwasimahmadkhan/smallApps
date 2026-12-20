import zipfile
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" ' \
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def para(*runs):
    return "<w:p>" + "".join(runs) + "</w:p>"


def run(text):
    return f'<w:r><w:t xml:space="preserve">{text}</w:t></w:r>'


def make_docx(path, body, footnote=None, header=None, pages=None, main="word/document.xml"):
    rels = [f'<Relationship Id="rId1" Type="{REL}/officeDocument" Target="{main}"/>']
    doc_rels = []
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(main, f'<w:document {W}><w:body>{body}</w:body></w:document>')
        if footnote is not None:
            z.writestr("word/footnotes.xml", f'<w:footnotes {W}><w:footnote w:type="separator"><w:p><w:r>'
                       f'<w:separator/></w:r></w:p></w:footnote><w:footnote>{footnote}</w:footnote></w:footnotes>')
            doc_rels.append(f'<Relationship Id="rId5" Type="{REL}/footnotes" Target="footnotes.xml"/>')
        if header is not None:
            z.writestr("word/header1.xml", f'<w:hdr {W}>{header}</w:hdr>')
            doc_rels.append(f'<Relationship Id="rId6" Type="{REL}/header" Target="header1.xml"/>')
        if pages is not None:
            z.writestr("docProps/app.xml", f'<Properties xmlns="http://schemas.openxmlformats.org/'
                       f'officeDocument/2006/extended-properties"><Pages>{pages}</Pages></Properties>')
        z.writestr("_rels/.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                   'relationships">' + "".join(rels) + "</Relationships>")
        d, f = main.rsplit("/", 1)
        z.writestr(f"{d}/_rels/{f}.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                   'relationships">' + "".join(doc_rels) + "</Relationships>")
    return path


BOX = ('<w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing><w:txbxContent>'
       + para(run("Box text")) + '</w:txbxContent></w:drawing></mc:Choice><mc:Fallback><w:pict><w:txbxContent>'
       + para(run("Box text")) + '</w:txbxContent></w:pict></mc:Fallback></mc:AlternateContent></w:r>')
BODY = (para(run("Hel"), run("lo world"), '<w:del><w:r><w:delText>gone</w:delText></w:r></w:del>')
        + para(run("Price:"), "<w:r><w:tab/></w:r>", run("Rs 1,500 — only"))
        + para()
        + "<w:tbl><w:tr><w:tc>" + para(run("سلام دنیا")) + "</w:tc></w:tr></w:tbl>"
        + para(run("Intro"), BOX))


def test_counts_by_hand(tmp_path):
    # Hello world = 2 | Price: Rs 1,500 — only = 4 (the lone dash is not a word) | empty paragraph skipped
    # سلام دنیا = 2 | Intro = 1 | text box "Box text" = 2, counted once | footnote "Note one." = 2  -> 13 words
    p = make_docx(tmp_path / "essay.docx", BODY, footnote=para(run("Note one.")), header=para(run("Company Ltd")),
                  pages=3)
    c, pages = core.analyse(p)
    assert c.words == 13
    assert c.paragraphs == 6
    # no spaces: Helloworld 10 + Price:Rs1,500—only 18 + سلامدنیا 8 + Intro 5 + Boxtext 7 + Noteone. 8 = 56
    assert c.chars_no_spaces == 56
    # with spaces: 11 + 22 (the tab counts as one space) + 9 + 5 + 8 + 9 = 64
    assert c.chars_with_spaces == 64
    assert pages == "3"
    assert core.analyse(p, include_notes=False)[0].words == 9  # no footnote, no text box
    assert core.analyse(p, include_headers=True)[0].words == 15  # + Company Ltd


def test_many_files_and_total(tmp_path):
    make_docx(tmp_path / "a.docx", para(run("One two three")))
    make_docx(tmp_path / "b.docx", para(run("Four five")) + para(run("six")), main="word/document2.xml")
    (tmp_path / "~$a.docx").write_bytes(b"lock")  # Word's lock file is ignored
    r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "notes": True, "headers": False})
    assert r.items[0] == ("Total words", "6")
    assert r.items[1] == ("Documents counted", "2 of 2")
    assert [row[:2] for row in r.rows] == [["a.docx", 3], ["b.docx", 3], ["Total", 6]]
    assert r.rows[1][4] == 2 and r.rows[0][5] == "—"


def test_damaged_and_wrong_files_are_skipped(tmp_path):
    make_docx(tmp_path / "good.docx", para(run("fine")))
    (tmp_path / "fake.docx").write_text("not a zip")
    with zipfile.ZipFile(tmp_path / "sheet.docx", "w") as z:
        z.writestr("xl/workbook.xml", "<workbook/>")
    with zipfile.ZipFile(tmp_path / "evil.docx", "w") as z:
        z.writestr("word/document.xml", '<!DOCTYPE x [<!ENTITY a "aaaa">]><w:document/>')
    (tmp_path / "locked.docx").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 100)
    r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "notes": True, "headers": False})
    assert r.items[1] == ("Documents counted", "1 of 5")
    skipped = {row[0]: row[1] for row in r.rows}
    assert "old .doc or damaged" in skipped["fake.docx"]
    assert "no document body" in skipped["sheet.docx"]
    assert "unsafe XML" in skipped["evil.docx"]
    assert "password-protected" in skipped["locked.docx"]


def test_bad_inputs(tmp_path):
    base = {"files": "", "folder": "", "recursive": False, "notes": True, "headers": False}
    with pytest.raises(InputError, match="Choose some Word files"):
        app.compute(base)
    old = tmp_path / "old.doc"
    old.write_bytes(b"\xd0\xcf\x11\xe0")
    with pytest.raises(InputError, match="save it as .docx"):
        app.compute({**base, "files": str(old)})
    with pytest.raises(InputError, match="No Word .docx files"):
        app.compute({**base, "folder": str(tmp_path)})
    with pytest.raises(InputError, match="Folder not found"):
        app.compute({**base, "folder": str(tmp_path / "missing")})
