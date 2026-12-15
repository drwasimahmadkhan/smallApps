from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_convert_formats(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "a.png", (60, 40), mode="RGBA")
    make_test_image(tmp_path / "b.jpg", (60, 40), exif_orientation=6)
    for fmt, ext in [("WebP", ".webp"), ("PNG", ".png"), ("JPG", ".jpg"), ("TIFF", ".tif"), ("BMP", ".bmp")]:
        r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "format": fmt, "quality": "80",
                         "keep": True, "out": str(tmp_path / fmt)})
        assert r.items[0][1] == "2 of 2"
        names = sorted(p.name for p in (tmp_path / fmt).iterdir())
        assert names == ["a" + ext, "b" + ext]
    b = Image.open(tmp_path / "PNG" / "b.png")
    assert b.size == (40, 60) and b.getexif().get(0x0112) == 1 and b.getexif().get(0x0110) == "TestCam"
    assert Image.open(tmp_path / "PNG" / "a.png").mode == "RGBA"


def test_drop_metadata(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "b.jpg", gps=True)
    app.compute({"files": str(tmp_path / "b.jpg"), "folder": "", "recursive": False, "format": "WebP",
                 "quality": "80", "keep": False, "out": str(tmp_path / "o")})
    assert not Image.open(tmp_path / "o" / "b.webp").getexif()
