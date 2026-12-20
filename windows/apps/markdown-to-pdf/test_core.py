from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOTES = """# Physics Notes

Newton's **second law**: *force* equals `m * a`. See [Wikipedia](https://en.wikipedia.org/wiki/Newton).
Same paragraph.  
After a hard break.

## Lists

- First point
  - Nested point
- [x] done task

1. One
2. Two

> A quote.

```
code line
```

| Quantity | Unit | Value |
|---|:---:|---:|
| Mass | kg | 10 |

Setext Heading
--------------

Arrow \u2192 and caf\u00e9.
"""


def convert(tmp_path, text=NOTES, name="notes.md", **kw):
    src = tmp_path / name
    src.write_text(text, encoding="utf-8")
    v = {"files": str(src), "page": "A4", "size": "11", "odd": core.ODD[0], "numbers": True, "folder": ""}
    v.update(kw)
    return core.run(v)


def test_widths_from_the_font_metrics():
    # Helvetica: H 722 + e 556 + l 222 + l 222 + o 556 = 2278/1000 em; Helvetica-Bold: 722+556+278+278+611 = 2445
    assert core.width("Hello", "R", 10) == pytest.approx(22.78)
    assert core.width("Hello", "B", 10) == pytest.approx(24.45)
    assert core.width("abc", "C", 10) == pytest.approx(18.0)   # Courier is 600 units for every letter


def test_markdown_becomes_text_bookmarks_and_page_numbers(tmp_path):
    from pypdf import PdfReader

    r = convert(tmp_path)
    assert dict(r.items)["PDFs made"] == "1" and dict(r.items)["Headings made into bookmarks"] == "3"
    text = pdf_texts(tmp_path / "notes.pdf")[0]
    for piece in ("Physics Notes", "Newton's second law: force equals m * a. See Wikipedia "
                  "(https://en.wikipedia.org/wiki/Newton).", "After a hard break.", "Nested point", "[x] done task",
                  "1. One", "A quote.", "code line", "Mass kg 10", "Arrow -> and caf\u00e9.", "Page 1 of 1"):
        assert piece in text, piece
    rd = PdfReader(str(tmp_path / "notes.pdf"))
    assert rd.outline[0].title == "Physics Notes"
    assert [o.title for o in rd.outline[1]] == ["Lists", "Setext Heading"]
    assert rd.metadata.title == "Physics Notes"


def test_long_notes_flow_over_pages_and_nothing_is_overwritten(tmp_path):
    rows = "\n".join(f"| Row {i} | {i * 3} |" for i in range(1, 121))
    long = "# Big\n\n" + ("A sentence that fills the line. " * 40 + "\n\n") * 6 + "| Name | Value |\n|---|---|\n" + rows
    convert(tmp_path, long, "big.md")
    texts = pdf_texts(tmp_path / "big.pdf")
    assert len(texts) >= 3 and f"Page 2 of {len(texts)}" in texts[1]
    assert texts[-1].count("Name Value") == 1 and "Row 120 360" in texts[-1]   # header repeated on each new page
    (tmp_path / "keep.pdf").write_bytes(b"mine")
    r = convert(tmp_path, "# Keep\n", "keep.md", numbers=False, page="Letter")
    assert (tmp_path / "keep.pdf").read_bytes() == b"mine" and dict(r.items)["Saved as"].endswith("keep (2).pdf")
    assert "Page 1" not in pdf_texts(tmp_path / "keep (2).pdf")[0]


def test_letters_outside_the_fonts(tmp_path):
    urdu = "# Notes\n\nOK line\n\u0627\u0631\u062f\u0648 text\n"
    with pytest.raises(InputError, match="line 4"):
        convert(tmp_path, urdu, "u.md")
    assert not (tmp_path / "u.pdf").exists()
    r = convert(tmp_path, urdu, "u.md", odd=core.ODD[1])
    assert dict(r.items)["Characters printed as ?"] == "4" and "???? text" in pdf_texts(tmp_path / "u.pdf")[0]


def test_bad_input_is_refused(tmp_path):
    (tmp_path / "a.docx").write_text("x")
    for kw, msg in ((dict(files=""), "Choose the Markdown files"),
                    (dict(files=str(tmp_path / "missing.md")), "File not found"),
                    (dict(files=str(tmp_path / "a.docx")), "not a Markdown file"),
                    (dict(size="40"), "at most 16"), (dict(size="big"), "valid number"),
                    (dict(folder=str(tmp_path / "nope")), "Folder not found")):
        src = tmp_path / "n.md"
        src.write_text("# x\n", encoding="utf-8")
        v = {"files": str(src), "page": "A4", "size": "11", "odd": core.ODD[0], "numbers": True, "folder": ""}
        v.update(kw)
        with pytest.raises(InputError, match=msg):
            core.run(v)
    with pytest.raises(InputError, match="empty"):
        convert(tmp_path, "\n\n  \n", "e.md")


def test_spec():
    assert app.SPEC["name"] == "Markdown to PDF" and app.SPEC["tagline"] == "Convert Markdown notes to PDF"
