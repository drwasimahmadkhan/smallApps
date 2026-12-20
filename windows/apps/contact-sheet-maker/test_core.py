from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_sheets(tmp_path):
    from PIL import Image

    for i in range(7):
        make_test_image(tmp_path / f"p{i}.jpg", (300, 200), color=(i * 30, 100, 200))
    (tmp_path / "bad.png").write_bytes(b"x")
    r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "cols": "3", "cell": "100",
                     "per_sheet": "4", "captions": True, "title": "Holiday", "format": "JPG", "out": ""})
    assert r.items[0][1] == "2" and [row[1] for row in r.rows] == [3, 4]
    assert "bad.png" in r.note
    sheet = Image.open(tmp_path / "contact sheets" / "contact sheet 01.jpg")
    assert sheet.width == 3 * 100 + 4 * 6


def test_fit_text():
    from PIL import Image, ImageDraw

    d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    f = core.font(12)
    t = core.fit_text(d, "a very long file name indeed.jpg", f, 60)
    assert "…" in t and t.endswith(".jpg") and d.textlength(t, font=f) <= 60


def base(tmp_path, **kw):
    return {"files": "", "folder": str(tmp_path), "recursive": False, "cols": "3", "cell": "100", "per_sheet": "4",
            "captions": True, "title": "", "format": "JPG", "out": str(tmp_path / "o"), **kw}


def test_layout_by_hand():
    # cell 100: gap 6, caption 20 high; 7 photos in 3 columns = 3 rows
    assert core.layout(7, 3, 100, True, False) == (3 * 100 + 4 * 6, 3 * 120 + 4 * 6)  # (324, 384)
    # with a title: + 100 // 5 + 2 * 6 = 32
    assert core.layout(7, 3, 100, True, True) == (324, 416)
    assert core.layout(1, 1, 60, False, False) == (72, 72)


def test_pdf_pages_and_transparent_png_on_white(tmp_path):
    from pypdf import PdfReader
    from PIL import Image

    for i in range(5):
        make_test_image(tmp_path / f"p{i}.png", (80, 80), mode="RGBA", color=(255, 0, 0))
    r = app.compute(base(tmp_path, format="PDF (one page per sheet)", per_sheet="3"))
    assert r.items[:2] == [("Sheets", "2"), ("Photos placed", "5 of 5")]
    assert len(PdfReader(str(tmp_path / "o" / "contact sheets.pdf")).pages) == 2
    app.compute(base(tmp_path, format="PNG", captions=False, out=str(tmp_path / "png")))
    sheet = Image.open(tmp_path / "png" / "contact sheet 01.png").convert("RGB")
    r, g, b = sheet.getpixel((6 + 50, 6 + 50))  # half-transparent red over white -> pink, not dark
    assert r > 250 and 120 < g < 135 and 120 < b < 135


def test_bad_inputs(tmp_path):
    make_test_image(tmp_path / "a.jpg")
    with pytest.raises(InputError, match="too large"):
        app.compute(base(tmp_path, cols="20", cell="1000", per_sheet="500"))
    with pytest.raises(InputError, match="Columns must be at least 1"):
        app.compute(base(tmp_path, cols="0"))
    with pytest.raises(InputError, match="Preview size"):
        app.compute(base(tmp_path, cell="10"))
    with pytest.raises(InputError, match="Choose some images"):
        app.compute(base(tmp_path, folder=""))


def test_second_run_skips_own_sheets_and_16_bit_grey(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "a.jpg")
    Image.new("I;16", (100, 100), 30000).save(tmp_path / "g16.png")
    args = base(tmp_path, recursive=True, out="", captions=False, format="PNG", cols="2")
    r1 = app.compute(args)
    r2 = app.compute(args)  # the first run's 'contact sheets/contact sheet 01.png' is not a photo to add
    assert r1.items[1] == ("Photos placed", "2 of 2") and r2.items[1] == ("Photos placed", "2 of 2")
    sheet = Image.open(tmp_path / "contact sheets" / "contact sheet 01.png").convert("RGB")
    gx = 6 + 100 + 6 + 50  # second cell's centre: gap 6, cell 100
    assert 115 <= sheet.getpixel((gx, 56))[0] <= 117  # grey, not white
    assert core.is_own_output(Path("contact sheet 12 (2).jpg")) and not core.is_own_output(Path("contact.jpg"))
