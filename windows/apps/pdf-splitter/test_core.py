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
