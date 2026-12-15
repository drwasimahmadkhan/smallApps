from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_border(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "a.jpg", (200, 100))
    app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "size": "10", "unit": "pixels",
                 "color": "#000", "out": str(tmp_path / "o")})
    img = Image.open(tmp_path / "o" / "a.jpg")
    assert img.size == (220, 120) and max(img.getpixel((2, 2))) < 20
    app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "size": "5", "unit": "% of shorter side",
                 "color": "white", "out": str(tmp_path / "p")})
    assert Image.open(tmp_path / "p" / "a.jpg").size == (210, 110)


def test_colors():
    assert core.parse_color("#FF8800") == (255, 136, 0) and core.parse_color("grey") == (128, 128, 128)
    with pytest.raises(InputError):
        core.parse_color("purple-ish")
