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
    assert Path(r.items[1][1]).name == "x.pdf"
    assert pdf_texts(Path(r.items[1][1])) == ["C", "A", "B"]


def test_empty_pages(tmp_path):
    src = make_pdf(tmp_path / "s.pdf", ["A"])
    with pytest.raises(InputError):
        app.compute({"file": str(src), "pages": " ", "out": ""})
