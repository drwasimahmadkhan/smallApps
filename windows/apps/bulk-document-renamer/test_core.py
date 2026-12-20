import os
import zipfile
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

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


def with_title(path: Path, title: str) -> Path:
    with zipfile.ZipFile(path, "a") as z:
        z.writestr("docProps/core.xml", '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/'
                   f'metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{title}</dc:title>'
                   "</cp:coreProperties>")
    return path


def pdf_with_title(path: Path, lines: list[str], title: str | None) -> Path:
    make_pdf(path, lines)
    if title is not None:
        w = PdfWriter(clone_from=PdfReader(str(path)))
        w.add_metadata({"/Title": title})
        with open(path, "wb") as f:
            w.write(f)
    return path


def styled_heading(text: str) -> str:
    return f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>'


def setup(tmp_path):
    d = tmp_path / "docs"
    d.mkdir()
    with_title(make_docx(d / "scan0001.docx", [para("Some intro")]), "Annual Budget 2025: Draft")
    make_docx(d / "Doc1.docx", [para("To whom it may concern"), styled_heading("Leave Application")])
    pdf_with_title(d / "file.pdf", ["Rent Agreement", "Page 1"], "Microsoft Word - rent agreement.docx")
    pdf_with_title(d / "untitled.pdf", ["Electricity Bill March"], "Untitled")
    (d / "notes.txt").write_text("\n\n  Meeting notes 12/05  \nmore", encoding="utf-8")
    (d / "readme.md").write_text("# Leave Application\n", encoding="utf-8")
    (d / "empty.txt").write_text("   \n 123 \n", encoding="utf-8")
    return d


def base(folder, **kw):
    v = {"folder": str(folder), "types": list(app.TYPES)[0], "source": core.SOURCES[0], "template": "{title}",
         "max_len": "80", "subfolders": False, "action": app.ACTIONS[0]}
    v.update(kw)
    return v


def test_titles_found_by_hand(tmp_path):
    d = setup(tmp_path)
    r = app.compute(base(d))
    got = {row[0]: (row[1], row[3]) for row in r.rows}
    assert got["scan0001.docx"] == ("Annual Budget 2025 - Draft.docx", "title property")  # ':' is not allowed
    assert got["Doc1.docx"] == ("Leave Application.docx", "heading")                       # Heading 1 beats line 1
    assert got["file.pdf"] == ("rent agreement.pdf", "title property")                    # "Microsoft Word - " dropped
    assert got["untitled.pdf"] == ("Electricity Bill March.pdf", "first line")             # "Untitled" ignored
    assert got["notes.txt"] == ("Meeting notes 12-05.txt", "first line")
    assert got["readme.md"] == ("Leave Application.md", "first line")
    assert got["empty.txt"][0] == "—" and "skipped" in r.rows[[x[0] for x in r.rows].index("empty.txt")][4]
    assert dict(r.items)["To rename"] == "6"
    assert (d / "scan0001.docx").exists()  # preview renames nothing


def test_rename_then_undo(tmp_path):
    d = setup(tmp_path)
    app.compute(base(d, action=app.ACTIONS[1]))
    names = sorted(p.name for p in d.iterdir())
    assert "Annual Budget 2025 - Draft.docx" in names and "Electricity Bill March.pdf" in names
    assert core.LOG in names and "scan0001.docx" not in names and "empty.txt" in names
    app.compute(base(d, action=app.ACTIONS[2]))
    assert sorted(p.name for p in d.iterdir()) == sorted(["scan0001.docx", "Doc1.docx", "file.pdf", "untitled.pdf",
                                                          "notes.txt", "readme.md", "empty.txt"])


def test_same_titles_existing_files_and_swaps(tmp_path):
    d = tmp_path / "t"
    d.mkdir()
    (d / "a.txt").write_text("b")          # a.txt says "b", b.txt says "a": they swap names
    (d / "b.txt").write_text("a")
    (d / "x.txt").write_text("Report")
    (d / "y.txt").write_text("Report")
    (d / "Report.txt.bak").write_text("")
    (d / "z.txt").write_text("12345")       # no title: keeps its name, which nothing may take
    (d / "q.txt").write_text("z")
    rows = {r["path"].name: r for r in core.plan(core.list_docs(d, False), "{title}", True, 80)}
    assert rows["x.txt"]["new"] == "Report.txt" and rows["y.txt"]["new"] == "Report (2).txt"
    assert rows["q.txt"]["new"] == "z (2).txt"
    assert rows["a.txt"]["new"] == "b.txt" and rows["b.txt"]["new"] == "a.txt"
    core.apply(list(rows.values()), None)
    assert (d / "a.txt").read_text() == "a" and (d / "b.txt").read_text() == "b"
    assert (d / "z.txt").read_text() == "12345"


def test_long_titles_reserved_names_and_template(tmp_path):
    assert core.safe_name("A very long title about the quarterly sales review", 20) == "A very long title"
    assert core.safe_name("Con", 80) == "Con (document)"
    assert core.safe_name('What? "Now" / Later.', 80) == "What Now - Later"
    d = tmp_path / "s"
    d.mkdir()
    (d / "old.txt").write_text("Minutes")
    os.utime(d / "old.txt", (1_700_000_000, 1_700_000_000))
    from datetime import datetime
    day = datetime.fromtimestamp(1_700_000_000).strftime("%Y-%m-%d")
    r = app.compute(base(d, template="{date} {title} ({name})"))
    assert r.rows[0][1] == f"{day} Minutes (old).txt"


def test_links_not_followed(tmp_path):
    d = setup(tmp_path)
    out = tmp_path / "elsewhere"
    out.mkdir()
    (out / "secret.txt").write_text("Secret plan")
    try:
        os.symlink(out, d / "link", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("cannot make a link here")
    assert "secret.txt" not in [p.name for p in core.list_docs(d, True)]


def test_bad_inputs_are_refused(tmp_path):
    d = setup(tmp_path)
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute(base(""))
    with pytest.raises(InputError, match="must contain \\{title\\}"):
        app.compute(base(d, template="{name}-{date}"))
    with pytest.raises(InputError, match="at least 10"):
        app.compute(base(d, max_len="5"))
    with pytest.raises(InputError, match="No rename log"):
        app.compute(base(d, action=app.ACTIONS[2]))
    e = tmp_path / "e"
    e.mkdir()
    (e / "photo.jpg").write_bytes(b"x")
    with pytest.raises(InputError, match="No documents found"):
        app.compute(base(e))
    (e / "bad.docx").write_text("not a zip")
    with pytest.raises(InputError, match="Nothing to rename"):
        app.compute(base(e, action=app.ACTIONS[1]))
    assert "not a readable .docx" in app.compute(base(e)).rows[0][4]


def test_text_decoding_never_crashes_and_keeps_urdu(tmp_path):
    urdu = "بجلی کا بل".encode("utf-8")                       # "electricity bill" in Urdu, 2 bytes per letter
    raw = urdu + b"\n" + "ا".encode("utf-8") * 40000         # 80,000+ bytes: the 64 KB sample cuts a letter in half
    assert core.decode_start(raw[:65535]).splitlines()[0] == "بجلی کا بل"
    assert core.decode_start(b"Invoice \x81\x8d total") .startswith("Invoice ")      # bytes cp1252 lacks
    assert core.decode_start("Quote".encode("utf-16")) == "Quote"          # UTF-16 with its byte-order mark
    d = tmp_path / "u"
    d.mkdir()
    (d / "x.txt").write_bytes(raw)
    (d / "y.txt").write_bytes(b"\x81\x8d\x8f\n\x90Price list {date}\n")
    r = app.compute(base(d))
    got = {row[0]: row[1] for row in r.rows}
    assert got["x.txt"] == "بجلی کا بل.txt"
    assert got["y.txt"] == "Price list {date}.txt"            # braces in a title are not treated as tokens


def test_own_log_never_replaces_a_users_file_and_undo_reports_missing(tmp_path):
    d = tmp_path / "v"
    d.mkdir()
    (d / "a.txt").write_text("Gas bill\n")
    (d / "b.txt").write_text("Water bill\n")
    (d / core.LOG).write_text("my list\n")
    with pytest.raises(InputError, match="not this app's undo log"):
        app.compute(base(d, action=app.ACTIONS[1]))
    assert (d / core.LOG).read_text() == "my list\n" and (d / "a.txt").exists()
    (d / core.LOG).unlink()
    r = app.compute(base(d, action=app.ACTIONS[1]))
    assert dict(r.items)["Renamed"] == "2"
    (d / "Water bill.txt").unlink()
    r = app.compute(base(d, action=app.ACTIONS[2]))
    assert dict(r.items)["Files given their old names back"] == "1"
    assert dict(r.items)["Not found (left as they are)"] == "1" and r.rows == [["Water bill.txt"]]
    assert sorted(p.name for p in d.iterdir()) == ["a.txt"]
