from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

PASSPORT = "Passport 35×45 mm (Pakistan, UK, EU, India)"


def run(tmp_path, files, **kw):
    v = {"files": files, "size": PASSPORT, "paper": "A4 (210×297 mm)", "copies": "0", "margin": "5", "gap": "2",
         "dpi": "300", "cut_lines": False, "format": core.FORMATS[1], "out": str(tmp_path / "out")}
    v.update(kw)
    return app.compute(v)


def test_how_many_fit_by_hand():
    # A4 210×297, margin 5, gap 2 -> usable 200×287; upright 35×45: (202/37 = 5) × (289/47 = 6) = 30,
    # sideways 45×35 would give (202/47 = 4) × (289/37 = 7) = 28
    a4 = core.layout((210, 297), (35, 45), 5, 2)
    assert (a4["cols"], a4["rows"], a4["turned"]) == (5, 6, False)
    # the well-known 8 passport photos on 4×6 paper: sideways, 2 across × 4 down
    p46 = core.layout((101.6, 152.4), (35, 45), 2, 2)
    assert (p46["per_page"], p46["turned"]) == (8, True)
    # two 4×6 prints fit on A4 only when turned sideways
    assert core.layout((210, 297), (101.6, 152.4), 5, 2)["per_page"] == 2
    # US 2×2 in on Letter: (207.9/52.8 = 3) × (271.4/52.8 = 5) = 15
    assert core.layout((215.9, 279.4), (50.8, 50.8), 5, 2)["per_page"] == 15
    # grid centred: 5×35 + 4×2 = 183 mm wide -> starts at (210-183)/2 = 13.5 mm; 6×45 + 5×2 = 280 -> 8.5 mm
    assert a4["spots"][0] == (13.5, 8.5)


def test_a4_page_pixels_by_hand(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "me.jpg", (700, 900), color=(200, 30, 30))
    r = run(tmp_path, str(tmp_path / "me.jpg"))
    assert r.items[0] == ("Photos per page", "30 (5 × 6)") and r.items[1] == ("Pages", "1")
    page = Image.open(tmp_path / "out" / "print page 01.jpg")
    assert page.size == (2480, 3508)  # A4 at 300 DPI: 210/25.4×300 = 2480.3, 297/25.4×300 = 3507.9
    assert round(page.info["dpi"][0]) == 300
    # first photo at 13.5 mm = 159 px, 8.5 mm = 100 px; 35 mm = 413 px wide
    rgb = page.convert("RGB")
    assert rgb.getpixel((159 + 200, 100 + 260))[0] > 150 and rgb.getpixel((100, 50)) == (255, 255, 255)
    assert rgb.getpixel((159 + 413 + 10, 300)) == (255, 255, 255)  # the 2 mm gap after the first photo


def test_copies_pages_and_pdf(tmp_path):
    from pypdf import PdfReader

    make_test_image(tmp_path / "a.jpg", (300, 400))
    make_test_image(tmp_path / "b.png", (400, 300), color=(0, 0, 200))
    r = run(tmp_path, f"{tmp_path / 'a.jpg'};{tmp_path / 'b.png'}", copies="20", format=core.FORMATS[0],
            cut_lines=True)
    assert r.items[1] == ("Pages", "2")  # 40 photos, 30 per page
    assert r.rows[0][1:] == [30, "a.jpg, b.png"] and r.rows[1][1:] == [10, "b.png"]
    pdf = PdfReader(str(tmp_path / "out" / "print layout.pdf"))
    box = pdf.pages[0].mediabox
    assert len(pdf.pages) == 2 and abs(float(box.width) - 595.3) < 1 and abs(float(box.height) - 841.9) < 1  # A4 in points


def test_landscape_photo_as_4x6_print(tmp_path):
    from PIL import Image

    img = Image.new("RGB", (600, 400), (255, 0, 0))
    img.paste((0, 0, 255), (0, 0, 300, 400))  # left half blue
    out, _ = core.prepare(img, 101.6, 152.4, False, (300, 200))  # landscape cell
    assert out.size == (300, 200) and out.getpixel((10, 100)) == (0, 0, 255) and out.getpixel((290, 100)) == (255, 0, 0)


def test_bad_inputs(tmp_path):
    make_test_image(tmp_path / "a.jpg")
    (tmp_path / "broken.jpg").write_bytes(b"x")
    with pytest.raises(InputError, match="Choose one or more photos"):
        run(tmp_path, "")
    with pytest.raises(InputError, match="does not fit"):
        run(tmp_path, str(tmp_path / "a.jpg"), size="5×7 in (5R)", paper="4×6 in photo paper")
    with pytest.raises(InputError, match="DPI"):
        run(tmp_path, str(tmp_path / "a.jpg"), dpi="2000")
    with pytest.raises(InputError, match="50 is the most"):
        run(tmp_path, str(tmp_path / "a.jpg"), copies="500", size="4×6 in (4R)")
    with pytest.raises(InputError, match="could be opened"):
        run(tmp_path, str(tmp_path / "broken.jpg"))
    r = run(tmp_path, f"{tmp_path / 'a.jpg'};{tmp_path / 'broken.jpg'}", copies="1")
    assert r.rows[-1][0] == "broken.jpg" and r.rows[-1][1].startswith("Skipped")
    assert "may print soft" in r.note  # 120×80 px is far too small for a 35×45 mm print at 300 DPI
