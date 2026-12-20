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
    r = app.compute(base(src, skip_first=True))
    out = Path(r.items[1][1])
    t = pdf_texts(out)
    assert "Page" not in t[0] and "Page 1 of 2" in t[1] and "Page 2 of 2" in t[2]
    assert dict(r.items)["First number"] == "Page 1 of 2" and dict(r.items)["Last number"] == "Page 2 of 2"


def test_overlapping_ranges_number_each_page_once(tmp_path):
    # by hand: "2-3, 2, 3" is pages 2 and 3 once each -> "2 / 3" and "3 / 3" when starting at 2
    src = make_pdf(tmp_path / "a.pdf", ["A", "B", "C"])
    r = app.compute(base(src, format="1 / N", pages="2-3, 2, 3", start="2"))
    t = pdf_texts(Path(r.items[1][1]))
    assert t[0] == "A" and t[1].count("/") == 1 and "2 / 3" in t[1] and "3 / 3" in t[2]
    assert dict(r.items)["Pages numbered"] == "2"
    with pytest.raises(InputError, match="too wide"):
        app.compute(base(src, prefix="X" * 60, size="48"))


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


def test_roman_by_hand():
    assert [core.roman(n) for n in (1, 4, 9, 14, 40, 90, 400, 1994)] == ["i", "iv", "ix", "xiv", "xl", "xc", "cd", "mcmxciv"]
    with pytest.raises(InputError, match="1 to 3999"):
        core.roman(0)


def test_roman_front_matter_and_outside_corners(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["A", "B", "C", "D"])
    out = Path(app.compute(base(src, format="i, ii, iii (roman)", pages="1-3",
                                position="Bottom outside (books: right on odd, left on even)")).items[1][1])
    t = pdf_texts(out)
    assert t[0].endswith("i") and t[1].endswith("ii") and t[2].endswith("iii") and t[3] == "D"
    # x of the number on page 1 (odd) is at the right margin, page 2 (even) at the left margin (28 pt)
    assert core.side("Bottom outside (books: right on odd, left on even)", 1) == "right"
    assert core.side("Bottom outside (books: right on odd, left on even)", 2) == "left"
    assert core.side("Top centre", 2) == "centre"


def test_more_bad_input(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["A", "B"])
    with pytest.raises(InputError, match="where"):
        app.compute(base(src, position="Middle"))
    with pytest.raises(InputError, match="1 to 3999"):
        app.compute(base(src, format="i, ii, iii (roman)", start="0"))
    with pytest.raises(InputError, match="at most 48"):
        app.compute(base(src, size="100"))
