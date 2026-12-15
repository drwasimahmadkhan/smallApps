from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_ico_sizes(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "logo.png", (300, 150), mode="RGBA")
    r = app.compute({"files": str(tmp_path / "logo.png"), "folder": "", "sizes": "16, 32 256",
                     "shape": "Pad to square", "out": ""})
    ico = Image.open(tmp_path / "logo.ico")
    assert sorted(ico.info["sizes"]) == [(16, 16), (32, 32), (256, 256)]
    assert r.items[0][1] == "1 of 1"
    app.compute({"files": str(tmp_path / "logo.png"), "folder": "", "sizes": "48", "shape": "Crop the middle", "out": ""})
    assert (tmp_path / "logo (2).ico").exists()


def test_pad_is_transparent():
    from PIL import Image

    sq = core.square(Image.new("RGB", (100, 50), "red"), True)
    assert sq.size == (100, 100) and sq.getpixel((0, 0))[3] == 0 and sq.getpixel((50, 50))[:3] == (255, 0, 0)


def test_bad_sizes():
    for s in ("", "abc", "4", "512"):
        with pytest.raises(InputError):
            core.parse_sizes(s)
