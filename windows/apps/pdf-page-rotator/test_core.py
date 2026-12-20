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
    out = Path(r.items[2][1])
    assert r.items[:2] == [("Pages rotated", "2 of 3"), ("Which pages", "2-3")]
    assert [p.rotation for p in PdfReader(str(out)).pages] == [0, 270, 270]
    assert out.name == "s rotated.pdf" and PdfReader(str(src)).pages[1].rotation == 0


def test_bad_pages(tmp_path):
    src = make_pdf(tmp_path / "s.pdf", ["A"])
    with pytest.raises(InputError):
        app.compute({"file": str(src), "pages": "2", "angle": "180°", "out": ""})


def test_even_pages_adds_to_existing_rotation_and_undo(tmp_path):
    from pypdf import PdfReader, PdfWriter

    src = make_pdf(tmp_path / "scan.pdf", ["1", "2", "3", "4", "5"])
    w = PdfWriter(clone_from=str(src))
    w.pages[3].rotate(90)  # page 4 already turned 90
    with open(tmp_path / "pre.pdf", "wb") as f:
        w.write(f)
    r = app.compute({"file": str(tmp_path / "pre.pdf"), "pages": "even", "angle": "180°", "out": ""})
    out = Path(r.items[2][1])
    assert [p.rotation for p in PdfReader(str(out)).pages] == [0, 180, 0, 270, 0]  # 90 + 180 = 270
    assert r.items[1] == ("Which pages", "2, 4")
    r = app.compute({"file": str(out), "pages": "all", "angle": "Back to normal (undo rotation)", "out": ""})
    assert [p.rotation for p in PdfReader(r.items[2][1]).pages] == [0] * 5
    assert pdf_texts(Path(r.items[2][1])) == ["1", "2", "3", "4", "5"]


def test_describe_and_odd():
    assert core.describe([0, 1, 2, 4, 6, 7]) == "1-3, 5, 7-8"
    assert core.choose("odd", 5) == [0, 2, 4]
    with pytest.raises(InputError, match="no even pages"):
        core.choose("even", 1)


def test_more_bad_input(tmp_path):
    src = make_pdf(tmp_path / "s.pdf", ["A", "B"])
    with pytest.raises(InputError, match="not a page or range"):
        app.compute({"file": str(src), "pages": "first", "angle": "180°", "out": ""})
    with pytest.raises(InputError, match="how far"):
        app.compute({"file": str(src), "pages": "1", "angle": "45°", "out": ""})
    with pytest.raises(InputError, match="Choose the PDF"):
        app.compute({"file": "", "pages": "1", "angle": "180°", "out": ""})


def test_turns_stay_between_0_and_270(tmp_path):
    """By hand: 270 + 180 = 450, which is 90 after a full turn; -90 + 90 = 0; a damaged 45 counts as 0 (nearest
    quarter turn), so + 90 clockwise = 90; an upright page + 90 anti-clockwise = 270."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import NameObject, NumberObject

    src = make_pdf(tmp_path / "s.pdf", ["A", "B", "C", "D"])
    w = PdfWriter(clone_from=str(src))
    for i, turn in ((0, 270), (1, -90), (2, 45)):
        w.pages[i][NameObject("/Rotate")] = NumberObject(turn)
    with open(tmp_path / "odd.pdf", "wb") as f:
        w.write(f)
    r = app.compute({"file": str(tmp_path / "odd.pdf"), "pages": "1", "angle": "180°", "out": ""})
    assert PdfReader(r.items[2][1]).pages[0].rotation == 90
    r = app.compute({"file": str(tmp_path / "odd.pdf"), "pages": "2-3", "angle": "90° clockwise", "out": ""})
    assert [p.rotation for p in PdfReader(r.items[2][1]).pages] == [270, 0, 90, 0]
    r = app.compute({"file": str(tmp_path / "odd.pdf"), "pages": "4", "angle": "90° anti-clockwise", "out": ""})
    assert PdfReader(r.items[2][1]).pages[3].rotation == 270
