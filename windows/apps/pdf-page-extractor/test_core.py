from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_extract_in_order(tmp_path):
    src = make_pdf(tmp_path / "s.pdf", ["A", "B", "C", "D"])
    r = app.compute({"file": str(src), "pages": "3, 1-2", "out": str(tmp_path / "x")})
    assert Path(r.items[2][1]).name == "x.pdf"
    assert pdf_texts(Path(r.items[2][1])) == ["C", "A", "B"]
    assert r.items[:2] == [("Pages saved", "3 of 4"), ("Original pages in the new file", "3, 1, 2")]


def test_empty_pages(tmp_path):
    src = make_pdf(tmp_path / "s.pdf", ["A"])
    with pytest.raises(InputError):
        app.compute({"file": str(src), "pages": " ", "out": ""})


def test_remove_pages(tmp_path):
    src = make_pdf(tmp_path / "s.pdf", ["A", "B", "C", "D", "E"])
    r = app.compute({"file": str(src), "pages": "2, 4-", "mode": "Remove these pages", "out": ""})
    out = Path(r.items[2][1])
    assert out.name == "s trimmed.pdf" and pdf_texts(out) == ["A", "C"]
    assert r.items[0] == ("Pages saved", "2 of 5")
    with pytest.raises(InputError, match="remove every page"):
        app.compute({"file": str(src), "pages": "all", "mode": "Remove these pages", "out": ""})


def test_open_ended_and_out_of_range(tmp_path):
    src = make_pdf(tmp_path / "s.pdf", ["A", "B", "C"])
    r = app.compute({"file": str(src), "pages": "2-", "out": ""})
    assert pdf_texts(Path(r.items[2][1])) == ["B", "C"]
    with pytest.raises(InputError, match="outside 1 to 3"):
        app.compute({"file": str(src), "pages": "0", "out": ""})
    with pytest.raises(InputError, match="outside 1 to 3"):
        app.compute({"file": str(src), "pages": "3-1", "out": ""})
