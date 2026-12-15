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
    out = Path(r.items[1][1])
    assert pdf_texts(out) == ["A1", "A2", "B1"]
    r2 = app.compute({"files": f"{a};{b}", "order": "By file name", "bookmarks": False, "out": ""})
    assert Path(r2.items[1][1]).name == "merged (2).pdf"
    assert pdf_texts(Path(r2.items[1][1])) == ["B1", "A1", "A2"]


def test_errors(tmp_path):
    a = make_pdf(tmp_path / "a.pdf", ["A"])
    with pytest.raises(InputError):
        app.compute({"files": str(a), "order": "As listed", "bookmarks": True, "out": ""})
    bad = tmp_path / "bad.pdf"
    bad.write_text("not a pdf")
    with pytest.raises(InputError):
        app.compute({"files": f"{a};{bad}", "order": "As listed", "bookmarks": True, "out": ""})
