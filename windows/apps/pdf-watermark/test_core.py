from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def base(src, **kw):
    d = {"file": str(src), "text": "DRAFT COPY", "position": "Diagonal across the page", "size": "60",
         "opacity": "25", "pages": "all", "out": ""}
    d.update(kw)
    return d


@pytest.mark.parametrize("pos", core.POSITIONS)
def test_stamp_every_page(tmp_path, pos):
    src = make_pdf(tmp_path / "a.pdf", ["Body one", "Body two"])
    out = Path(app.compute(base(src, position=pos)).items[1][1])
    texts = pdf_texts(out)
    assert all("Body" in t and "DRAFT COPY" in t for t in texts)


def test_text_stays_on_page():
    for pos in core.POSITIONS:
        it = core.items("A LONG WATERMARK TEXT THAT IS QUITE WIDE INDEED", pos, 80, 0.3)(612, 792)[0]
        assert 0 <= it["x"] <= 612 and 0 <= it["y"] <= 792


def test_pages_and_rotated(tmp_path):
    from pypdf import PdfReader, PdfWriter

    src = make_pdf(tmp_path / "a.pdf", ["One", "Two", "Three"])
    w = PdfWriter(clone_from=PdfReader(str(src)))
    w.pages[1].rotate(90)
    rot = tmp_path / "rot.pdf"
    with open(rot, "wb") as f:
        w.write(f)
    out = Path(app.compute(base(rot, pages="2")).items[1][1])
    texts = pdf_texts(out)
    assert "DRAFT" not in texts[0] and "DRAFT" in texts[1] and "DRAFT" not in texts[2]


def test_bad_input(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["x"])
    with pytest.raises(InputError):
        app.compute(base(src, text="  "))
    with pytest.raises(InputError):
        app.compute(base(src, text="خفیہ"))
    with pytest.raises(InputError):
        app.compute(base(src, opacity="0"))
