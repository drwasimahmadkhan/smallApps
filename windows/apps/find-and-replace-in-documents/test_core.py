import os
import zipfile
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


def setup(tmp_path):
    d = tmp_path / "contracts"
    (d / "2025").mkdir(parents=True)
    make_docx(d / "a.docx", [para("Agreement between ABC Traders and the ", "Cli", "ent."),
                             para("abc traders will pay Rs. 50,000 by June 2024.")], header=para("ABC Traders 2024"))
    make_docx(d / "2025" / "b.docx", [para("Nothing to see here. ABCD Traders is another firm.")])
    (d / "~$a.docx").write_bytes(b"lock")      # Word's lock file: ignored
    (d / "broken.docx").write_text("not a docx")
    (d / "notes.txt").write_text("ABC Traders")
    return d


def base(folder, **kw):
    v = {"files": "", "folder": str(folder), "subfolders": True, "find": "ABC Traders", "replace": "XYZ & Sons",
         "more": "", "match_case": False, "whole_words": True, "mode": core.MODES[0], "out": ""}
    v.update(kw)
    return v


def test_preview_counts_by_hand_and_changes_nothing(tmp_path):
    d = setup(tmp_path)
    before = (d / "a.docx").read_bytes()
    r = app.compute(base(d))
    rows = {row[0]: row for row in r.rows}
    # a.docx: "ABC Traders" in the body, "abc traders" (any case) and the header = 3; b.docx: "ABCD Traders" is not a whole word
    assert rows["a.docx"][1:] == [3, "would change"]
    assert rows[os.path.join("2025", "b.docx")][1:] == [0, "no matches"]
    assert rows["broken.docx"][2].startswith("skipped")
    assert "~$a.docx" not in rows and "notes.txt" not in rows
    assert dict(r.items)["Matches"] == "3" and dict(r.items)["Skipped"] == "1"
    assert (d / "a.docx").read_bytes() == before


def test_copies_in_new_folder_keep_originals(tmp_path):
    d = setup(tmp_path)
    r = app.compute(base(d, mode=core.MODES[1], more="2024 => 2025\nClient => Customer"))
    out = tmp_path / "contracts (replaced)"
    assert [p.name for p in out.iterdir()] == ["a.docx"]  # only changed files are saved
    text = core.docx_text(out / "a.docx")
    assert "Agreement between XYZ & Sons and the Customer." in text  # "Cli"+"ent" across runs
    assert "XYZ & Sons will pay Rs. 50,000 by June 2025." in text and "XYZ & Sons 2025" in text
    assert "ABC Traders" in core.docx_text(d / "a.docx")
    assert '"2024" → "2025": 2' in r.note and '"Client" → "Customer": 1' in r.note


def test_in_place_with_backup_match_case_and_no_chaining(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    make_docx(d / "c.docx", [para("Cat cat CAT. A B")])
    r = app.compute(base(d, find="cat", replace="dog", match_case=True, more="A => B\nB => C",
                         mode=core.MODES[2]))
    assert r.rows[0][1:] == [3, "replaced (backup c.docx.bak)"]
    # only the lower-case 'cat' changes; A becomes B and the old B becomes C in one pass (no A -> B -> C chain)
    assert core.docx_text(d / "c.docx").startswith("Cat dog CAT. B C")
    with zipfile.ZipFile(d / "c.docx.bak") as z:
        assert b"Cat cat CAT" in z.read("word/document.xml")
    assert app.confirm(base(d, mode=core.MODES[2])) is not None
    r = app.compute(base("", files=str(d / "c.docx"), find="dog", replace="cow", mode=core.MODES[1]))
    assert r.rows[0][2] == "saved as c.docx" and (d / "replaced copies" / "c.docx").is_file()


def test_whole_words_next_to_symbols(tmp_path):
    finder = core.make_finder([("Rs.", "PKR")], False, True)
    assert [(s, e) for s, e, _ in finder("Pay Rs. 500, not Rs.500 or MRs.")] == [(4, 7), (17, 20)]
    finder = core.make_finder([("rate", "fee")], False, False)
    assert len(finder("Rate, rates, ACCURATE")) == 3  # not whole words: inside other words too


def test_junction_or_link_is_not_followed(tmp_path):
    d = setup(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    make_docx(outside / "secret.docx", [para("ABC Traders")])
    try:
        os.symlink(outside, d / "link", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("cannot make a link here")
    names = [p.name for p in core.gather("", str(d), True)]
    assert "secret.docx" not in names and "a.docx" in names


def test_bad_inputs_are_refused(tmp_path):
    d = setup(tmp_path)
    with pytest.raises(InputError, match="Enter the text to find"):
        app.compute(base(d, find="", replace="x"))
    with pytest.raises(InputError, match="needs =>"):
        app.compute(base(d, more="2024 to 2025"))
    with pytest.raises(InputError, match="listed twice"):
        app.compute(base(d, more="abc traders => Q"))
    with pytest.raises(InputError, match="Choose Word files or a folder"):
        app.compute(base(""))
    with pytest.raises(InputError, match="No .docx files"):
        app.compute(base(tmp_path, subfolders=False))
    with pytest.raises(InputError, match="not a DOCX file"):
        app.compute(base("", files=str(d / "notes.txt")))
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(base(d, mode=core.MODES[1], out=str(tmp_path / "missing")))


def test_read_only_file_is_left_alone_and_user_part_file_survives(tmp_path):
    import stat
    d = tmp_path / "ro"
    d.mkdir()
    make_docx(d / "locked.docx", [para("ABC Traders")])
    make_docx(d / "open.docx", [para("ABC Traders and abc traders")])
    (d / "open.docx.part").write_text("my own file")             # never overwritten or removed
    os.chmod(d / "locked.docx", stat.S_IREAD)
    try:
        r = app.compute(base(d, mode=core.MODES[2]))
        rows = {row[0]: row for row in r.rows}
        assert rows["locked.docx"][1:] == [0, "skipped: the file is read-only, so it was left as it is"]
        assert rows["open.docx"][1:] == [2, "replaced (backup open.docx.bak)"]       # both spellings, 2 matches
        assert sorted(p.name for p in d.iterdir()) == ["locked.docx", "open.docx", "open.docx.bak", "open.docx.part"]
        assert (d / "open.docx.part").read_text() == "my own file"
        assert core.docx_text(d / "open.docx").startswith("XYZ & Sons and XYZ & Sons")
        assert core.docx_text(d / "locked.docx").startswith("ABC Traders")
        assert dict(r.items)["Skipped"] == "1"
    finally:
        os.chmod(d / "locked.docx", stat.S_IREAD | stat.S_IWRITE)
