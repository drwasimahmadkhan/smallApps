from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_plans():
    assert core.plan(5, "Every N pages", 2) == [[0, 1], [2, 3], [4]]
    assert core.plan(3, "Every page") == [[0], [1], [2]]
    assert core.plan(6, "Custom ranges", ranges="1-2; 5-") == [[0, 1], [4, 5]]
    with pytest.raises(InputError):
        core.plan(6, "Custom ranges", ranges=" ")
    with pytest.raises(InputError):
        core.plan(6, "Custom ranges", ranges="1-9")


def test_split_files(tmp_path):
    src = make_pdf(tmp_path / "doc.pdf", ["P1", "P2", "P3"])
    r = app.compute({"file": str(src), "mode": "Every N pages", "every": "2", "ranges": "", "out": ""})
    folder = Path(r.items[1][1])
    files = sorted(folder.iterdir())
    assert [f.name for f in files] == ["doc part 01 (p1-2).pdf", "doc part 02 (p3).pdf"]
    assert pdf_texts(files[0]) == ["P1", "P2"]
    r2 = app.compute({"file": str(src), "mode": "Every page", "every": "1", "ranges": "", "out": ""})
    assert Path(r2.items[1][1]).name == "doc parts (2)"


def test_bookmark_chapters(tmp_path):
    from pypdf import PdfWriter

    src = make_pdf(tmp_path / "book.pdf", [f"P{i}" for i in range(1, 7)])
    w = PdfWriter(clone_from=str(src))
    ch1 = w.add_outline_item(title="Chapter 1: Intro", page_number=1)   # page 2
    w.add_outline_item(title="1.1 detail", page_number=2, parent=ch1)  # nested: stays inside chapter 1
    w.add_outline_item(title="Chapter 2/Methods", page_number=4)       # page 5
    with open(tmp_path / "marked.pdf", "wb") as f:
        w.write(f)
    r = app.compute({"file": str(tmp_path / "marked.pdf"), "mode": core.MODES[3], "every": "x", "ranges": "",
                     "out": str(tmp_path / "ch")})
    # page 1 has no chapter -> 'Start'; chapter 1 = pages 2-4; chapter 2 = pages 5-6
    assert [row[0] for row in r.rows] == ["marked part 01 Start (p1).pdf", "marked part 02 Chapter 1 Intro (p2-4).pdf",
                                          "marked part 03 Chapter 2 Methods (p5-6).pdf"]
    assert pdf_texts(tmp_path / "ch" / r.rows[1][0]) == ["P2", "P3", "P4"]
    with pytest.raises(InputError, match="no bookmarks"):
        app.compute({"file": str(src), "mode": core.MODES[3], "every": "", "ranges": "", "out": ""})


def test_existing_folder_not_overwritten_and_unused_pages(tmp_path):
    src = make_pdf(tmp_path / "doc.pdf", ["P1", "P2", "P3", "P4"])
    v = {"file": str(src), "mode": "Custom ranges", "every": "", "ranges": "2; 4", "out": str(tmp_path / "o")}
    r = app.compute(v)
    assert r.items[2:] == [("Pages in the PDF", "4"), ("Pages not in any file", "2")]
    r = app.compute(v)
    assert sorted(p.name for p in (tmp_path / "o").iterdir()) == [
        "doc part 01 (p2) (2).pdf", "doc part 01 (p2).pdf", "doc part 02 (p4) (2).pdf", "doc part 02 (p4).pdf"]


def test_bad_inputs(tmp_path):
    one = make_pdf(tmp_path / "one.pdf", ["only"])
    with pytest.raises(InputError, match="only one page"):
        app.compute({"file": str(one), "mode": "Every page", "every": "", "ranges": "", "out": ""})
    with pytest.raises(InputError, match="whole number"):
        app.compute({"file": str(one), "mode": "Every N pages", "every": "1.5", "ranges": "", "out": ""})
    with pytest.raises(InputError, match="outside 1 to 1"):
        app.compute({"file": str(one), "mode": "Custom ranges", "every": "", "ranges": "1-2", "out": ""})


def test_long_names_are_shortened_and_comma_ranges_explained(tmp_path):
    long_stem = ("Annual report of the district education office for the session 2025 to 2026 " * 2)[:120].strip()
    src = make_pdf(tmp_path / (long_stem + ".pdf"), ["P1", "P2", "P3"])
    r = app.compute({"file": str(src), "mode": "Custom ranges", "every": "", "ranges": "1-2, 3",
                     "out": str(tmp_path / "o")})
    name = r.rows[0][0]
    assert name.endswith("~ part 01 (p1-3).pdf") and len(name) <= 80 + len("~ part 01 (p1-3).pdf")
    assert pdf_texts(tmp_path / "o" / name) == ["P1", "P2", "P3"]
    assert "separated by commas" in r.note
    r = app.compute({"file": str(src), "mode": "Custom ranges", "every": "", "ranges": "1-2; 3",
                     "out": str(tmp_path / "o")})
    assert r.note == "" and len(r.rows) == 2
