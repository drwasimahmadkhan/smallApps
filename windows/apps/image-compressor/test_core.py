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


def base(tmp_path, **kw):
    return {"files": "", "folder": str(tmp_path), "recursive": False, "quality": "75", "max_side": "2560",
            "format": "Same as original", "strip": True, "out": str(tmp_path / "o"), **kw}


def test_small_image_with_size_limit_never_grows(tmp_path):
    noisy(tmp_path / "tiny.jpg", (64, 64), quality=30)
    r = app.compute(base(tmp_path, quality="100", strip=False))  # 64 px is under the 2560 limit
    assert (tmp_path / "o" / "tiny.jpg").read_bytes() == (tmp_path / "tiny.jpg").read_bytes()
    assert r.items[3] == ("Saved", "0%")


def test_location_removed_even_if_file_does_not_shrink(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "gps.jpg", (64, 64), gps=True)
    r = app.compute(base(tmp_path, quality="100", max_side="0", strip=True))
    out = Image.open(tmp_path / "o" / "gps.jpg")
    assert not out.getexif().get_ifd(0x8825)  # no GPS block left
    assert "kept original" not in r.rows[0][3]


def test_webp_and_totals(tmp_path):
    from PIL import Image

    noisy(tmp_path / "a.jpg", (300, 200))
    r = app.compute(base(tmp_path, format="WebP", max_side="150", quality="50"))
    assert Image.open(tmp_path / "o" / "a.webp").size == (150, 100)
    before, after = (tmp_path / "a.jpg").stat().st_size, (tmp_path / "o" / "a.webp").stat().st_size
    assert r.items[3] == ("Saved", f"{(1 - after / before) * 100:.0f}%")
    assert r.items[0] == ("Images", "1 of 1")


def test_bad_inputs(tmp_path):
    noisy(tmp_path / "a.jpg", (32, 32))
    with pytest.raises(InputError, match="Quality"):
        app.compute(base(tmp_path, quality="0"))
    with pytest.raises(InputError, match="at least 16"):
        app.compute(base(tmp_path, max_side="5"))
    with pytest.raises(InputError, match="valid number"):
        app.compute(base(tmp_path, max_side="big"))
    with pytest.raises(InputError, match="Choose some images"):
        app.compute(base(tmp_path, folder=""))
