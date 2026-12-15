from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def base(src, **kw):
    d = {"file": str(src), "mode": "Change filled boxes only", "title": "", "author": "", "subject": "",
         "keywords": "", "out": ""}
    d.update(kw)
    return d


def test_edit_and_keep(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["x"])
    r = app.compute(base(src, title="Report", author="Ali"))
    out = Path(r.items[0][1])
    assert core.read_meta(out)["title"] == "Report"
    r2 = app.compute(base(out, subject="Q3"))
    m = core.read_meta(Path(r2.items[0][1]))
    assert m == {"title": "Report", "author": "Ali", "subject": "Q3", "keywords": ""}
    assert pdf_texts(Path(r2.items[0][1])) == ["x"]


def test_clear_and_show(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["x"])
    out = Path(app.compute(base(src, title="T", author="A")).items[0][1])
    cleared = Path(app.compute(base(out, mode="Set exactly as typed (empty clears)", title="New")).items[0][1])
    assert core.read_meta(cleared) == {"title": "New", "author": "", "subject": "", "keywords": ""}
    shown = app.compute(base(cleared, mode="Only show current details"))
    assert dict(shown.items)["Author"] == "(empty)"
