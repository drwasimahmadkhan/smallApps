from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_styles(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "c.jpg", color=(200, 30, 30))
    make_test_image(tmp_path / "t.png", mode="RGBA")
    for style in core.STYLES:
        r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "style": style,
                         "threshold": "100", "out": str(tmp_path / style[:4])})
        assert r.items[0][1] == "2 of 2"
    g = Image.open(tmp_path / "Gray" / "c.jpg")
    assert g.mode == "L"
    bw = Image.open(tmp_path / "Blac" / "c.jpg")
    assert set(v for _, v in bw.getcolors()) <= set(range(0, 20)) | set(range(236, 256))
    assert Image.open(tmp_path / "Sepi" / "t.png").mode == "RGBA"
    r, gr, b = Image.open(tmp_path / "Sepi" / "c.jpg").getpixel((5, 5))
    assert r > gr > b
