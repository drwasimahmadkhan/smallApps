from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_merge_in_order_and_never_overwrite(tmp_path):
    a = make_pdf(tmp_path / "b_first.pdf", ["A1", "A2"])
    b = make_pdf(tmp_path / "a_second.pdf", ["B1"])
    r = app.compute({"files": f"{a};{b}", "order": "As listed", "bookmarks": True, "out": ""})
    out = Path(r.items[2][1])
    assert pdf_texts(out) == ["A1", "A2", "B1"]
    assert r.rows == [[1, "b_first.pdf", 2, "1-2"], [2, "a_second.pdf", 1, "3"]]
    r2 = app.compute({"files": f"{a};{b}", "order": "By file name", "bookmarks": False, "out": ""})
    assert Path(r2.items[2][1]).name == "merged (2).pdf"
    assert pdf_texts(Path(r2.items[2][1])) == ["B1", "A1", "A2"]


def test_errors(tmp_path):
    a = make_pdf(tmp_path / "a.pdf", ["A"])
    with pytest.raises(InputError):
        app.compute({"files": str(a), "order": "As listed", "bookmarks": True, "out": ""})
    bad = tmp_path / "bad.pdf"
    bad.write_text("not a pdf")
    with pytest.raises(InputError):
        app.compute({"files": f"{a};{bad}", "order": "As listed", "bookmarks": True, "out": ""})


def test_natural_order_and_bookmarks(tmp_path):
    from pypdf import PdfReader

    p10 = make_pdf(tmp_path / "part10.pdf", ["X"])
    p2 = make_pdf(tmp_path / "Part2.pdf", ["Y1", "Y2", "Y3"])
    r = app.compute({"files": f"{p10};{p2}", "order": "By file name", "bookmarks": True,
                     "out": str(tmp_path / "book")})
    out = tmp_path / "book.pdf"
    assert r.items[:2] == [("Pages in merged PDF", "4"), ("Files merged", "2")]
    assert pdf_texts(out) == ["Y1", "Y2", "Y3", "X"]
    rd = PdfReader(str(out))
    marks = [(o.title, rd.get_destination_page_number(o)) for o in rd.outline if not isinstance(o, list)]
    assert marks == [("Part2", 0), ("part10", 3)]


def test_locked_file_refused(tmp_path):
    from pypdf import PdfWriter

    a = make_pdf(tmp_path / "a.pdf", ["A"])
    w = PdfWriter(clone_from=str(a))
    w.encrypt("secret")
    with open(tmp_path / "locked.pdf", "wb") as f:
        w.write(f)
    with pytest.raises(InputError, match="password protected"):
        app.compute({"files": f"{a};{tmp_path / 'locked.pdf'}", "order": "As listed", "bookmarks": True, "out": ""})
    (tmp_path / "x.txt").write_text("x")
    with pytest.raises(InputError, match="not a PDF"):
        app.compute({"files": f"{a};{tmp_path / 'x.txt'}", "order": "As listed", "bookmarks": True, "out": ""})


def test_damaged_outline_falls_back_without_doubling_pages(tmp_path, monkeypatch):
    from pypdf import PdfWriter

    a = make_pdf(tmp_path / "a.pdf", ["A1", "A2"])
    b = make_pdf(tmp_path / "b.pdf", ["B1", "B2", "B3"])
    real_append = PdfWriter.append

    def broken_append(self, reader, *args, **kw):
        if "b.pdf" in str(getattr(reader, "stream", "")) or len(reader.pages) == 3:
            for page in reader.pages[:2]:  # adds some pages, then trips over the outline
                self.add_page(page)
            raise ValueError("bad outline")
        return real_append(self, reader, *args, **kw)

    monkeypatch.setattr(PdfWriter, "append", broken_append)
    r = app.compute({"files": f"{a};{b}", "order": "As listed", "bookmarks": True, "out": str(tmp_path / "m.pdf")})
    assert pdf_texts(tmp_path / "m.pdf") == ["A1", "A2", "B1", "B2", "B3"]
    assert r.rows[1] == [2, "b.pdf", 3, "3-5"]
    assert not list(tmp_path.glob("*.part"))
