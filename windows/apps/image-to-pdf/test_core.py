from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_pdf_pages(tmp_path):
    from pypdf import PdfReader

    make_test_image(tmp_path / "b.png", (400, 200), mode="RGBA")
    make_test_image(tmp_path / "a.jpg", (200, 400))
    r = app.compute({"files": f"{tmp_path / 'b.png'};{tmp_path / 'a.jpg'}", "folder": "", "order": "By file name",
                     "page": "A4", "orientation": "Auto", "margin": "10", "out": ""})
    pdf = PdfReader(r.items[1][1])
    sizes = [(round(float(p.mediabox.width)), round(float(p.mediabox.height))) for p in pdf.pages]
    assert sizes == [(595, 842), (842, 595)]
    assert r.items[1][1].endswith("a and more.pdf")


def test_small_image_not_enlarged():
    from PIL import Image

    page = core.page_for(Image.new("RGB", (100, 50), "red"), "A4", 10, "Portrait")
    assert page.size == (1240, 1754)
    assert dict((c, n) for n, c in page.getcolors())[(255, 0, 0)] == 5000


def test_image_size_and_margin(tmp_path):
    make_test_image(tmp_path / "a.jpg", (300, 100))
    r = app.compute({"files": str(tmp_path / "a.jpg"), "folder": "", "order": "As listed",
                     "page": "Same as each image", "orientation": "Auto", "margin": "0", "out": str(tmp_path / "x")})
    assert r.items[1][1].endswith("x.pdf")
    with pytest.raises(InputError):
        app.compute({"files": str(tmp_path / "a.jpg"), "folder": "", "order": "As listed", "page": "A4",
                     "orientation": "Auto", "margin": "60", "out": ""})
    with pytest.raises(InputError, match="page size"):
        app.compute({"files": str(tmp_path / "a.jpg"), "folder": "", "order": "As listed", "page": "A3",
                     "orientation": "Auto", "margin": "5", "out": ""})


def test_natural_order_letter_print_quality(tmp_path):
    from pypdf import PdfReader

    for name in ("page10.jpg", "page2.jpg", "Page1.jpg"):
        make_test_image(tmp_path / name, (100, 140))
    r = app.compute({"files": "", "folder": str(tmp_path), "order": "By file name", "page": "Letter",
                     "orientation": "Portrait", "margin": "0", "quality": "Print (300 dpi)", "out": ""})
    assert r.items[1][1].endswith("Page1 and more.pdf")  # Page1, page2, page10
    pdf = PdfReader(r.items[1][1])
    assert len(pdf.pages) == 3
    # Letter is 8.5 x 11 in = 612 x 792 pt; at 300 dpi 2550 x 3300 px -> 612 x 792
    assert [round(float(x)) for x in pdf.pages[0].mediabox[2:]] == [612, 792]
    assert r.items[3] == ("Skipped", "0")


def test_unreadable_images(tmp_path):
    (tmp_path / "x.jpg").write_bytes(b"junk")
    with pytest.raises(InputError, match="None of the images"):
        app.compute({"files": "", "folder": str(tmp_path), "order": "As listed", "page": "A4",
                     "orientation": "Auto", "margin": "10", "out": ""})
    assert core.natural_key(Path("a10.png")) > core.natural_key(Path("A9.png"))


def test_16_bit_scan_is_not_white_and_bad_orientation_refused(tmp_path):
    from PIL import Image

    Image.new("I;16", (60, 60), 16384).save(tmp_path / "scan16.png")  # a quarter of 65535 -> about 64 of 255
    page = core.page_for(core.open_image(tmp_path / "scan16.png"), "Same as each image", 0, "Auto")
    assert page.mode == "RGB" and 62 <= page.getpixel((30, 30))[0] <= 66
    with pytest.raises(InputError, match="orientation"):
        app.compute({"files": str(tmp_path / "scan16.png"), "folder": "", "order": "As listed", "page": "A4",
                     "orientation": "Sideways", "margin": "10", "out": ""})
    r = app.compute({"files": str(tmp_path / "scan16.png"), "folder": "", "order": "As listed", "page": "A4",
                     "orientation": "Portrait", "margin": "10", "out": ""})
    assert r.items[0] == ("Pages", "1")
    assert not list(tmp_path.glob("*.part"))  # no half-written file left behind


def test_same_as_image_uses_the_pictures_own_dpi(tmp_path):
    """A 300 dpi scan of an A4 page must come out A4, not twice as big at the 150 dpi default."""
    from PIL import Image
    from pypdf import PdfReader

    # 600 x 300 px saved at 200 dpi = 3 x 1.5 inches = 216 x 108 pt
    Image.new("RGB", (600, 300), "blue").save(tmp_path / "scan.png", dpi=(200, 200))
    # no dpi saved: the chosen quality (150 dpi) is used -> 600 / 150 x 72 = 288 x 144 pt
    Image.new("RGB", (600, 300), "green").save(tmp_path / "plain.jpg")
    r = app.compute({"files": f"{tmp_path / 'scan.png'};{tmp_path / 'plain.jpg'}", "folder": "",
                     "order": "As listed", "page": "Same as each image", "orientation": "Auto", "margin": "0",
                     "out": str(tmp_path / "both.pdf")})
    pages = PdfReader(r.items[1][1]).pages
    assert [[round(float(x)) for x in p.mediabox[2:]] for p in pages] == [[216, 108], [288, 144]]
    assert core.own_dpi(Image.new("RGB", (1, 1)), 150) == 150
