import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NOW = datetime(2025, 12, 15, 10, 30, tzinfo=timezone.utc)
OPF = "{http://www.idpf.org/2007/opf}"

BOOK = """The Road Home
by A. Writer

CHAPTER I

It was a dark and
stormy night; the rain
fell in torrents.

Tom & Jerry <3 ran.

Chapter 2: The Road
The road went on
and on.

But the chapter of life is long.
# Epilogue

The end.
"""


def base(files, **kw):
    v = {"files": str(files), "title": "", "author": "A. Writer", "language": app.LANG_NAMES[0],
         "chapters": core.CHAPTERS[0], "paragraphs": core.PARAGRAPHS[0], "cover": "", "out": ""}
    v.update(kw)
    return v


def read(epub: Path):
    z = zipfile.ZipFile(epub)
    return z, ET.fromstring(z.read("OEBPS/content.opf"))


def test_structure_is_a_valid_epub(tmp_path):
    src = tmp_path / "the_road.txt"
    src.write_text(BOOK, encoding="utf-8")
    r = app.compute(base(src), now=NOW)
    epub = tmp_path / "the road.epub"
    z, opf = read(epub)
    first = z.infolist()[0]
    assert first.filename == "mimetype" and first.compress_type == zipfile.ZIP_STORED
    assert z.read("mimetype") == b"application/epub+zip"
    assert b'full-path="OEBPS/content.opf"' in z.read("META-INF/container.xml")
    for item in opf.iter(f"{OPF}item"):  # every listed file is in the book and every page is well-formed XML
        data = z.read("OEBPS/" + item.get("href"))
        if item.get("href").endswith((".xhtml", ".ncx")):
            ET.fromstring(data)
    assert len(list(opf.iter(f"{OPF}itemref"))) == len(r.rows)
    meta = {el.get("property"): el.text for el in opf.iter(f"{OPF}meta")}
    assert meta["dcterms:modified"] == "2025-12-15T10:30:00Z"


def test_chapters_and_paragraphs_by_hand(tmp_path):
    src = tmp_path / "book.txt"
    src.write_text(BOOK, encoding="utf-8")
    r = app.compute(base(src, title="The Road Home"), now=NOW)
    # the opening lines, CHAPTER I, Chapter 2 and the "# Epilogue" Markdown heading (which needs no blank line);
    # "But the chapter of life is long." is a sentence, not a heading
    assert [row[1] for row in r.rows] == ["The Road Home", "CHAPTER I", "Chapter 2: The Road", "Epilogue"]
    # CHAPTER I: wrapped lines joined into 2 paragraphs, of 12 words and of 4 ("&" is not a word)
    assert r.rows[1][2:] == [2, 16]
    # Chapter 2 has no blank line after its heading: "The road went on and on." + "But the chapter..."
    assert r.rows[2][2] == 2
    z, _ = read(tmp_path / "The Road Home.epub")
    ch1 = z.read("OEBPS/ch002.xhtml").decode()
    assert "<p>It was a dark and stormy night; the rain fell in torrents.</p>" in ch1
    assert "<p>Tom &amp; Jerry &lt;3 ran.</p>" in ch1
    nav = z.read("OEBPS/nav.xhtml").decode()
    assert '<a href="ch003.xhtml">Chapter 2: The Road</a>' in nav
    assert core.heading("Part of me wanted to stay.", True) == "" and core.heading("Part Two: Home", True)
    # one decision for the whole book: a short chapter with no blank line inside is still joined
    assert core.detect_mode(["a\nb\n\nc\nd", "e\nf"]) == core.PARAGRAPHS[1]
    assert core.detect_mode(["line one\nline two\nline three\n"]) == core.PARAGRAPHS[2]


def test_line_paragraphs_files_as_chapters_and_cover(tmp_path):
    a, b = tmp_path / "01 poems.txt", tmp_path / "02.txt"
    a.write_text("# Spring\nline one\nline two\nline three\n", encoding="utf-8")
    b.write_text("no heading here\nsecond line\n", encoding="utf-8")
    cover = tmp_path / "c.png"
    Image.new("RGB", (60, 90), "teal").save(cover)
    r = app.compute(base(f"{a};{b}", chapters=core.CHAPTERS[1], cover=str(cover), title="Poems",
                         out=str(tmp_path / "poems")), now=NOW)
    # no blank lines, so every line is a paragraph; file 2 is titled by its file name
    assert [row[1:3] for row in r.rows] == [["Spring", 3], ["02", 2]]
    z, opf = read(tmp_path / "poems.epub")
    assert z.read("OEBPS/cover.png") == cover.read_bytes()
    assert any(i.get("properties") == "cover-image" for i in opf.iter(f"{OPF}item"))
    assert [i.get("idref") for i in opf.iter(f"{OPF}itemref")][0] == "cover"


def test_urdu_book_right_to_left_and_old_code_page(tmp_path):
    src = tmp_path / "kahani.txt"
    src.write_bytes("باب 1\n\nايک دن کي بات ہے\n".encode("cp1256"))  # Notepad "ANSI" on an Urdu PC
    r = app.compute(base(src, language="Urdu (right to left)", title="کہانی"), now=NOW)
    z, opf = read(tmp_path / "کہانی.epub")
    page = z.read("OEBPS/ch001.xhtml").decode()
    assert 'dir="rtl"' in page and "ايک دن کي بات ہے" in page
    assert opf.find(f"{OPF}spine").get("page-progression-direction") == "rtl"
    assert r.rows[0][1] == "باب 1" and "1256" in r.note


def test_same_text_same_book_id_and_no_overwrite(tmp_path):
    src = tmp_path / "x.txt"
    src.write_text("Hello there.\n", encoding="utf-8")
    app.compute(base(src), now=NOW)
    r = app.compute(base(src), now=NOW)
    assert dict(r.items)["Saved as"].endswith("x (2).epub")
    ids = [read(tmp_path / n)[1].find(f"{OPF}metadata").find("{http://purl.org/dc/elements/1.1/}identifier").text
           for n in ("x.epub", "x (2).epub")]
    assert ids[0] == ids[1] and ids[0].startswith("urn:uuid:")


def test_long_text_without_headings_is_split():
    body = ("word " * 50 + "\n\n") * 1000  # 252,000 characters, no headings
    parts = core.build_chapters([("big", body)], core.CHAPTERS[0], "Big")
    assert len(parts) == 2 and parts[0][0] == "Big — part 1"
    assert sum(len(p) for _, p in parts) == len(body)  # nothing lost at the cut


def test_bad_inputs_are_refused(tmp_path):
    with pytest.raises(InputError, match="Choose the text files"):
        app.compute(base(""), now=NOW)
    (tmp_path / "a.docx").write_text("x")
    with pytest.raises(InputError, match="is not a TXT/MD/TEXT file"):
        app.compute(base(tmp_path / "a.docx"), now=NOW)
    empty = tmp_path / "e.txt"
    empty.write_text(" \n\n ", encoding="utf-8")
    with pytest.raises(InputError, match="text is empty"):
        app.compute(base(empty), now=NOW)
    binary = tmp_path / "b.txt"
    binary.write_bytes(bytes(range(256)) * 20)
    with pytest.raises(InputError, match="not a text file"):
        app.compute(base(binary), now=NOW)
    good = tmp_path / "g.txt"
    good.write_text("Hi", encoding="utf-8")
    (tmp_path / "cover.jpg").write_text("not a picture")
    with pytest.raises(InputError, match="not a picture"):
        app.compute(base(good, cover=str(tmp_path / "cover.jpg")), now=NOW)
    with pytest.raises(InputError, match="under 200"):
        app.compute(base(good, title="T" * 201), now=NOW)
    assert not list(tmp_path.glob("*.epub")) and not list(tmp_path.glob("*.part"))
