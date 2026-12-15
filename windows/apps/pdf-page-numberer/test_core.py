from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def base(src, **kw):
    d = {"file": str(src), "format": "Page 1 of N", "position": "Bottom centre", "start": "1", "size": "11",
         "skip_first": False, "pages": "all", "prefix": "", "out": ""}
    d.update(kw)
    return d


def test_numbers(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["Cover", "Intro", "End"])
    out = Path(app.compute(base(src, skip_first=True)).items[1][1])
    t = pdf_texts(out)
    assert "Page" not in t[0] and "Page 1 of 2" in t[1] and "Page 2 of 2" in t[2]


@pytest.mark.parametrize("pos", core.POSITIONS)
def test_positions(tmp_path, pos):
    src = make_pdf(tmp_path / "a.pdf", ["A"], size=(842, 595))
    out = Path(app.compute(base(src, position=pos, format="- 1 -", start="7", prefix="DOC-1")).items[1][1])
    assert "DOC-1 - 7 -" in pdf_texts(out)[0]


def test_labels_and_errors(tmp_path):
    assert core.label("1 / N", 3, 9) == "3 / 9"
    src = make_pdf(tmp_path / "a.pdf", ["A"])
    with pytest.raises(InputError):
        app.compute(base(src, skip_first=True))
    with pytest.raises(InputError):
        app.compute(base(src, start="-1"))
