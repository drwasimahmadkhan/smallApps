import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf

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


CLAUSES = "Termination: terminate, termination\nGoverning law: governing law, laws of\nPayment: fee, rent\nArbitration: arbitration"


def setup(tmp_path):
    d = tmp_path / "contracts"
    (d / "old").mkdir(parents=True)
    make_docx(d / "lease.docx", [
        para("1. Parties"),
        para("12.3 Either party may ", "termi", "nate this lease with 30 days notice."),
        para("13. This lease is governed by the laws of Pakistan."),
        para("The monthly rent is Rs 50,000. The coffee machine is not included."),
    ])
    (d / "old" / "nda.txt").write_text("Confidential\n\nThe fee is nil.\n\nNo arbitration; courts of Lahore.\n",
                                       encoding="utf-8")
    make_pdf(d / "scan.pdf", ["Clause 5 Termination by either party", "Nothing else here"])
    (d / "broken.docx").write_text("x")
    (d / "~$lease.docx").write_text("lock")
    return d


def base(folder, **kw):
    v = {"files": "", "folder": str(folder), "subfolders": True, "clauses": CLAUSES, "whole_words": True,
         "view": app.VIEWS[0]}
    v.update(kw)
    return v


def test_matching_paragraphs_by_hand(tmp_path):
    d = setup(tmp_path)
    r = app.compute(base(d))
    lease = [row for row in r.rows if row[0] == "lease.docx"]
    # para 2: "terminate" split over runs; para 3: "laws of"; para 4: "rent" (and not "fee" inside "coffee")
    assert [(row[1], row[2], row[3]) for row in lease] == [("para 2", "12.3", "Termination"),
                                                          ("para 3", "13", "Governing law"),
                                                          ("para 4", "", "Payment")]
    nda = [row for row in r.rows if row[0] == os.path.join("old", "nda.txt")]
    assert [(row[1], row[3]) for row in nda] == [("para 2", "Payment"), ("para 3", "Arbitration")]
    pdf = [row for row in r.rows if row[0] == "scan.pdf"]
    assert pdf[0][1:4] == ["page 1", "Clause 5", "Termination"]
    items = dict(r.items)
    assert items["Documents searched"] == "3" and items["Matching paragraphs"] == "6"
    assert items["Could not be read"] == "1" and "broken.docx" in r.note


def test_overview_shows_missing_clauses(tmp_path):
    d = setup(tmp_path)
    r = app.compute(base(d, view=app.VIEWS[1]))
    rows = {row[0]: row for row in r.rows}
    assert r.columns == ["Document", "Termination", "Governing law", "Payment", "Arbitration", "Missing"]
    assert rows["lease.docx"][1:] == [1, 1, 1, "—", "Arbitration"]
    assert rows["scan.pdf"][-1] == "Governing law, Payment, Arbitration"
    assert dict(r.items)["Documents missing a clause type"] == "3"


def test_pdf_page_split_and_snippet():
    page = "1. Definitions\nIn this agreement words mean\nwhat they say.\n2. Term\nThe term is one year"
    # a numbered line starts a clause; its heading and wrapped lines join it until the next number
    assert core.split_page(page) == ["1. Definitions In this agreement words mean what they say.",
                                     "2. Term The term is one year"]
    assert core.split_page("Payment is due.\nLate fees apply\n\nSigned") == ["Payment is due.", "Late fees apply", "Signed"]
    long = "x " * 200 + "TERMINATION here " + "y " * 200
    s = core.snippet(long, 400, 411)
    assert s.startswith("…") and s.endswith("…") and "TERMINATION" in s and len(s) <= 302


def test_whole_words_and_phrases_over_line_breaks():
    pats = dict(core.matcher([("Pay", ["fee"]), ("Law", ["governing law"])], True))
    assert pats["Pay"].search("The Fee is due") and not pats["Pay"].search("coffee and feedback")
    assert pats["Law"].search("the governing\nlaw is")
    star = dict(core.matcher([("End", ["terminat*"]), ("Law", ["governing law*"])], True))
    assert [m.group() for m in star["End"].finditer("may terminate; termination; Terminated; determination")] == \
        ["terminate", "termination", "Terminated"]  # not inside "determination"
    assert star["Law"].search("the governing laws of Pakistan")
    defaults = dict(core.matcher(core.parse_clauses(core.DEFAULT_CLAUSES), True))
    assert defaults["Indemnity"].search("shall indemnify") and defaults["Indemnity"].search("the indemnity")
    with pytest.raises(InputError, match="2 letters before the"):
        core.parse_clauses("End: t*")
    loose = dict(core.matcher([("Pay", ["fee"])], False))
    assert loose["Pay"].search("coffee")


def test_bad_inputs_are_refused(tmp_path):
    d = setup(tmp_path)
    with pytest.raises(InputError, match="needs a name and key words"):
        app.compute(base(d, clauses="Termination terminate"))
    with pytest.raises(InputError, match="at least one key word"):
        app.compute(base(d, clauses="Termination: , ,"))
    with pytest.raises(InputError, match="List at least one clause"):
        app.compute(base(d, clauses="  \n"))
    with pytest.raises(InputError, match="different name"):
        app.compute(base(d, clauses="A: x\na: y"))
    with pytest.raises(InputError, match="Choose documents or a folder"):
        app.compute(base(""))
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(base(tmp_path / "nope"))
    with pytest.raises(InputError, match="not a DOCX/PDF/TXT file"):
        (tmp_path / "x.doc").write_text("x")
        app.compute(base("", files=str(tmp_path / "x.doc")))
