from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_extract_two(tmp_path):
    a = make_pdf(tmp_path / "a.pdf", ["Alpha one", "Alpha two"])
    b = make_pdf(tmp_path / "b.pdf", ["Beta"])
    (tmp_path / "a.txt").write_text("keep me")
    r = app.compute({"files": f"{a};{b}", "markers": True, "out": ""})
    assert dict(r.items) == {"Files": "2", "Pages": "3"}
    assert (tmp_path / "a.txt").read_text() == "keep me"
    txt = (tmp_path / "a (2).txt").read_text(encoding="utf-8")
    assert "--- Page 2 ---" in txt and "Alpha two" in txt
    assert (tmp_path / "b.txt").read_text(encoding="utf-8") == "--- Page 1 ---\nBeta\n"


def test_blank_page_note(tmp_path):
    a = make_pdf(tmp_path / "s.pdf", [""])
    r = app.compute({"files": str(a), "markers": False, "out": str(tmp_path / "out")})
    assert "scanned" in r.note and (tmp_path / "out" / "s.txt").exists()


def test_not_pdf(tmp_path):
    bad = tmp_path / "x.pdf"
    bad.write_text("not a pdf")
    with pytest.raises(InputError):
        app.compute({"files": str(bad), "markers": True, "out": ""})
