import json
import zipfile
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

MHT = (b"From: <Saved by OneNote>\r\nSubject: Shopping\r\nMIME-Version: 1.0\r\n"
       b'Content-Type: multipart/related; boundary="b1"\r\n\r\n--b1\r\n'
       b"Content-Type: text/html; charset=utf-8\r\nContent-Transfer-Encoding: quoted-printable\r\n\r\n"
       b"<html><head><title>Shopping</title><style>p{color:red}</style></head><body>"
       b"<p>Atta 10 kg =E2=80=93 Rs 1,850</p><ul><li>Daal</li><li>Chai <b>patti</b></li></ul>"
       b'<p><input type=3D"checkbox" checked>Paid bill</p>'
       b"<table><tr><td>Milk</td><td>200</td></tr><tr><td>Eggs</td><td>330</td></tr></table></body></html>\r\n"
       b"--b1--\r\n")

ENEX = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE en-export SYSTEM "http://xml.evernote.com/pub/evernote-export4.dtd">
<en-export><note><title>Meeting: Q4 / plan</title><content><![CDATA[<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd"><en-note><div>Agenda</div>
<div><en-todo checked="true"/>Budget</div><div><en-todo/>Hiring</div><div><a href="https://example.com/doc">the doc</a></div>
<en-media type="image/png" hash="abc"/></en-note>]]></content><created>20261210T093000Z</created>
<tag>work</tag><tag>2026</tag></note>
<note><title>Meeting: Q4 / plan</title><content><![CDATA[<en-note><p>Second note, same title</p></en-note>]]></content></note>
</en-export>"""


def make_docx(path, body):
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f"<w:document {w}><w:body>{body}</w:body></w:document>")
        z.writestr("docProps/core.xml", '<cp:coreProperties xmlns:cp="x" xmlns:dc="y"><dc:title>Lecture 3</dc:title>'
                                        "</cp:coreProperties>")
    return path


def form(**kw):
    v = {"files": "", "folder": "", "mode": core.EACH, "encoding": next(iter(core.ENCODINGS)),
         "endings": "Windows (CRLF)", "header": True, "set_date": True, "with_bin": False, "out": ""}
    v.update(kw)
    return v


def test_folder_of_mixed_notes_one_file_each(tmp_path):
    src = tmp_path / "Export"
    (src / "Keep").mkdir(parents=True)
    (src / "Shopping.mht").write_bytes(MHT)
    (src / "Evernote.enex").write_text(ENEX, encoding="utf-8")
    make_docx(src / "lecture.docx", '<w:p><w:r><w:t>Topic:</w:t><w:tab/><w:t>Cells</w:t></w:r></w:p>'
                                    '<w:p><w:pPr><w:numPr><w:ilvl w:val="1"/></w:numPr></w:pPr><w:r><w:t>Nucleus</w:t></w:r></w:p>')
    keep = {"title": "", "textContent": "", "isTrashed": False, "userEditedTimestampUsec": 1765957800000000,
            "listContent": [{"text": "Bread", "isChecked": True}, {"text": "Jam", "isChecked": False}],
            "labels": [{"name": "Home"}]}
    (src / "Keep" / "List.json").write_text(json.dumps(keep), encoding="utf-8")
    (src / "Keep" / "List.html").write_text("<p>same note as the json</p>", encoding="utf-8")
    (src / "Keep" / "Old.json").write_text(json.dumps({"title": "Old", "textContent": "x", "isTrashed": True}),
                                           encoding="utf-8")
    (src / "Notebook.one").write_bytes(b"\xe4\x52\x5c\x7b")
    r = core.run(form(folder=str(src)))
    out = tmp_path / "Notes as text"
    items = dict(r.items)
    assert items["Notes saved"] == "5" and items["Saved in folder"] == str(out) and items["Files not read"] == "2"

    shop = (out / "Shopping.txt").read_bytes()
    assert shop.startswith(b"\xef\xbb\xbfShopping\r\n")              # UTF-8 with BOM, Windows line endings
    text = shop.decode("utf-8-sig").replace("\r\n", "\n")
    assert "Atta 10 kg \u2013 Rs 1,850\n\n- Daal\n- Chai patti\n\n[x] Paid bill\n\nMilk\t200\nEggs\t330" in text
    assert "color" not in text
    note1 = (out / "Meeting Q4 plan.txt").read_text(encoding="utf-8-sig")
    assert "Tags: work, 2026" in note1 and "[x] Budget" in note1 and "[ ] Hiring" in note1
    assert "the doc (https://example.com/doc)" in note1 and "[attachment: image/png]" in note1
    assert (out / "Meeting Q4 plan (2).txt").is_file()                # same title: a second file, not replaced
    assert (out / "Lecture 3.txt").read_bytes().decode("utf-8-sig").endswith("Topic:\tCells\r\n  - Nucleus\r\n")
    keep_txt = (out / "Keep" / "List.txt")                            # subfolders are kept
    assert "[x] Bread\r\n[ ] Jam" in keep_txt.read_bytes().decode("utf-8-sig")
    assert int(keep_txt.stat().st_mtime) == 1765957800              # the note's own date
    assert not (out / "Keep" / "Old.txt").exists()                   # in Keep's bin
    reasons = {row[0]: row[3] for row in r.rows if row[1] in ("Not read", "Skipped")}
    assert "File > Export" in reasons["Notebook.one"] and "bin" in reasons["Old.json"]
    # a second run makes a new folder and never writes into the first, nor reads it as notes
    r2 = core.run(form(folder=str(src)))
    assert dict(r2.items)["Saved in folder"] == str(tmp_path / "Notes as text (2)")


def test_all_in_one_file_ansi_and_lf(tmp_path):
    (tmp_path / "a.html").write_text("<html><title>Fee \u2013 Dec</title><body><h1>Fees</h1><p>Paid  \n by "
                                     "Ali</p><pre>  a\n  b</pre></body></html>", encoding="utf-8")
    (tmp_path / "b.htm").write_bytes("<p>Caf\xe9 bill</p>".encode("cp1252"))
    r = core.run(form(files=f"{tmp_path / 'a.html'};{tmp_path / 'b.htm'}", mode=core.ONE_FILE,
                      encoding="Windows-1252 (ANSI, for old programs)", endings="Mac / Linux (LF)"))
    dest = tmp_path / "All notes - notes.txt"
    assert dict(r.items)["Saved as"] == str(dest)
    data = dest.read_bytes()
    assert b"\r\n" not in data and b"Caf\xe9 bill" in data           # ANSI bytes; the cp1252 page was read right
    text = data.decode("cp1252")
    assert text.startswith("Fee \u2013 Dec\n==========\n\nFees\n\nPaid by Ali\n\n  a\n  b\n")
    assert "\n" + "-" * 40 + "\n\nb\n==========\n\nCaf\xe9 bill\n" in text
    data2, bad = core.encode("Shukriya \u0634\u06a9\u0631\u06cc\u06c1", "Windows-1252 (ANSI, for old programs)", "\n")
    assert bad == 5 and data2 == b"Shukriya ?????" and "written as ?" not in r.note


def test_reading_details():
    assert core.html_to_text("<ol><li>one</li><li>two<ul><li>sub</li></ul></li></ol>")[1] == "1. one\n2. two\n  - sub"
    assert core.html_to_text("<p>a&nbsp;b &amp; c</p><script>x=1</script><br><br><br><p>d</p>")[1] == "a b & c\n\nd"
    # what LibreOffice and Word write: <li><p>..</p></li> and paragraphs inside table cells
    assert core.html_to_text("<ul><li><p>Nucleus</p></li></ul><table><tr><td><p>a</p><p>b</p></td><td><p>c</p>"
                             "</td></tr></table>")[1] == "- Nucleus\n\na b\tc"
    assert core.safe_name('Q4: "plan"?', "Note 1") == "Q4 plan" and core.safe_name("CON", "Note 2") == "Note 2"
    assert core.safe_name("...", "Note 3") == "Note 3"
    assert core.tidy("  \n\n\nx  \n\n\n\ny\n\n") == "x\n\ny"


def test_refusals(tmp_path):
    with pytest.raises(InputError, match="Choose the note files"):
        core.run(form())
    (tmp_path / "x.docx").write_bytes(b"not a zip")
    with pytest.raises(InputError, match="files or a folder, not both"):
        core.run(form(files=str(tmp_path / "x.docx"), folder=str(tmp_path)))
    with pytest.raises(InputError, match="No notes could be read. x.docx: not a Word"):
        core.run(form(files=str(tmp_path / "x.docx")))
    (tmp_path / "data.json").write_text('{"name": "not keep"}', encoding="utf-8")
    with pytest.raises(InputError, match="not a Google Keep note"):
        core.run(form(files=str(tmp_path / "data.json")))
    (tmp_path / "bomb.enex").write_text('<!DOCTYPE x [<!ENTITY a "aaaa">]><en-export/>', encoding="utf-8")
    with pytest.raises(InputError, match="entities"):
        core.run(form(files=str(tmp_path / "bomb.enex")))
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(InputError, match="No note files"):
        core.run(form(folder=str(empty)))
    with pytest.raises(InputError, match="Folder not found"):
        core.run(form(files=str(tmp_path / "x.docx"), out=str(tmp_path / "nope")))
    assert not list(tmp_path.glob("Notes as text*")) and not list(tmp_path.glob("*.txt"))
