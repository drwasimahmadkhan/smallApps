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
    assert len(texts) == 2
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


def test_diagonal_centre_by_hand():
    import math

    # "DRAFT" in Helvetica: D 722 + R 722 + A 667 + F 611 + T 611 = 3333/1000 em -> 199.98 pt at 60 pt
    assert abs(core.text_width("DRAFT", 60) - 199.98) < 1e-9
    it = core.items("DRAFT", "Diagonal across the page", 60, 0.3)(612, 792)[0]
    a = math.radians(it["angle"])
    assert abs(it["angle"] - math.degrees(math.atan2(792, 612))) < 1e-9  # 52.3 degrees, corner to corner
    # middle of the text = start + half the width along the line + 0.35 em up from the baseline
    cx = it["x"] + math.cos(a) * 199.98 / 2 - math.sin(a) * 60 * 0.35
    cy = it["y"] + math.sin(a) * 199.98 / 2 + math.cos(a) * 60 * 0.35
    assert abs(cx - 306) < 1e-6 and abs(cy - 396) < 1e-6


def test_long_text_shrinks_to_fit_width():
    it = core.items("W" * 40, "Top", 60, 0.3)(612, 792)[0]
    # W is 944/1000 em: 40 W at 60 pt = 2265.6 pt, so it shrinks to 90% of 612 = 550.8 pt wide
    assert abs(core.text_width("W" * 40, it["size"]) - 550.8) < 1e-6
    assert abs(it["x"] - (612 - 550.8) / 2) < 1e-6


def test_more_bad_input(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["x"])
    with pytest.raises(InputError, match="where"):
        app.compute(base(src, position="Left"))
    with pytest.raises(InputError, match="at least 6"):
        app.compute(base(src, size="2"))
    with pytest.raises(InputError, match="outside 1 to 1"):
        app.compute(base(src, pages="2"))


def test_small_page_keeps_text_inside():
    # A 144 x 72 pt ticket: 60 pt text is shrunk to fit and the top/bottom margins shrink with the page.
    for pos in ("Top", "Bottom", "Centre"):
        it = core.items("PAID", pos, 60, 0.3)(144, 72)[0]
        assert 0 <= it["y"] and it["y"] + it["size"] * 0.7 <= 72 + 1e-9
        assert 0 <= it["x"] and it["x"] + core.text_width("PAID", it["size"]) <= 144 + 1e-9
    # Letter size keeps the 36 pt margin: Top baseline = 792 - 36 - 0.7 x 60 = 714.
    assert abs(core.items("PAID", "Top", 60, 0.3)(612, 792)[0]["y"] - 714) < 1e-9


def test_says_when_permission_limits_are_not_kept(tmp_path):
    from pypdf import PdfReader, PdfWriter

    src = make_pdf(tmp_path / "a.pdf", ["Body"])
    w = PdfWriter(clone_from=PdfReader(str(src)))
    w.encrypt(user_password="", owner_password="owner-only", algorithm="AES-256", permissions_flag=0)
    limited = tmp_path / "limited.pdf"
    with open(limited, "wb") as f:
        w.write(f)
    r = app.compute(base(limited))
    out = Path(r.items[1][1])
    assert "DRAFT COPY" in pdf_texts(out)[0] and not PdfReader(str(out)).is_encrypted
    assert "does not keep them" in r.note
    plain = app.compute(base(src))
    assert "does not keep them" not in plain.note
