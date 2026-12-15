from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_rotate_selected(tmp_path):
    from pypdf import PdfReader

    src = make_pdf(tmp_path / "s.pdf", ["A", "B", "C"])
    r = app.compute({"file": str(src), "pages": "2-3", "angle": "90° anti-clockwise", "out": ""})
    out = Path(r.items[1][1])
    assert [p.rotation for p in PdfReader(str(out)).pages] == [0, 270, 270]
    assert out.name == "s rotated.pdf" and PdfReader(str(src)).pages[1].rotation == 0


def test_bad_pages(tmp_path):
    src = make_pdf(tmp_path / "s.pdf", ["A"])
    with pytest.raises(InputError):
        app.compute({"file": str(src), "pages": "2", "angle": "180°", "out": ""})
