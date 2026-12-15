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
