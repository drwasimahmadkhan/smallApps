from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def noisy(path, size=(800, 600), quality=98):
    import random

    from PIL import Image

    random.seed(1)
    img = Image.new("RGB", size)
    img.putdata([(random.randrange(256), random.randrange(256), random.randrange(256)) for _ in range(size[0] * size[1])])
    img.save(path, quality=quality)
    return path


def test_compress_smaller(tmp_path):
    from PIL import Image

    noisy(tmp_path / "big.jpg")
    r = app.compute({"files": str(tmp_path / "big.jpg"), "folder": "", "recursive": False, "quality": "60",
                     "max_side": "400", "format": "Same as original", "strip": True, "out": ""})
    out = tmp_path / "compressed" / "big.jpg"
    assert Image.open(out).size == (400, 300)
    assert out.stat().st_size < (tmp_path / "big.jpg").stat().st_size
    assert int(dict(r.items)["Saved"].rstrip("%")) > 50


def test_never_bigger(tmp_path):
    noisy(tmp_path / "tiny.jpg", (64, 64), quality=30)
    r = app.compute({"files": str(tmp_path / "tiny.jpg"), "folder": "", "recursive": False, "quality": "100",
                     "max_side": "0", "format": "Same as original", "strip": False, "out": str(tmp_path / "o")})
    assert (tmp_path / "o" / "tiny.jpg").read_bytes() == (tmp_path / "tiny.jpg").read_bytes()
    assert "kept original" in r.rows[0][3]


def test_png_palette(tmp_path):
    make_test_image(tmp_path / "s.png", (300, 300), mode="RGBA")
    app.compute({"files": str(tmp_path / "s.png"), "folder": "", "recursive": False, "quality": "70",
                 "max_side": "0", "format": "Same as original", "strip": True, "out": str(tmp_path / "o")})
    assert (tmp_path / "o" / "s.png").exists()
