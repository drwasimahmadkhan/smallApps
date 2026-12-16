from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_thumbs(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "wide.jpg", (1000, 500))
    sub = tmp_path / "sub"
    sub.mkdir()
    make_test_image(sub / "tall.png", (200, 800), mode="RGBA")
    base = {"files": "", "folder": str(tmp_path), "recursive": True, "size": "100", "square": False,
            "format": "JPG", "suffix": "_thumb", "out": str(tmp_path / "t")}
    app.compute(base)
    assert Image.open(tmp_path / "t" / "wide_thumb.jpg").size == (100, 50)
    assert Image.open(tmp_path / "t" / "tall_thumb.jpg").size == (25, 100)
    app.compute(dict(base, square=True, format="PNG", out=str(tmp_path / "s")))
    assert Image.open(tmp_path / "s" / "tall_thumb.png").size == (100, 100)


def test_size_limits(tmp_path):
    make_test_image(tmp_path / "a.jpg")
    with pytest.raises(InputError):
        app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "size": "5", "square": False,
                     "format": "JPG", "suffix": "", "out": ""})


def base(tmp_path, **kw):
    return {"files": "", "folder": str(tmp_path), "recursive": True, "size": "100", "square": False,
            "format": "JPG", "suffix": "_thumb", "out": "", **kw}


def test_rerun_skips_old_thumbnails_and_small_images_not_enlarged(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "small.png", (40, 60))
    r = app.compute(base(tmp_path, square=True))
    assert Image.open(tmp_path / "thumbnails" / "small_thumb.jpg").size == (40, 40)  # cropped, not blown up
    r = app.compute(base(tmp_path))
    assert r.items[0] == ("Thumbnails", "1 of 1")  # thumbnails/small_thumb.jpg was not picked up
    assert Image.open(tmp_path / "thumbnails (2)" / "small_thumb.jpg").size == (40, 60)


def test_odd_shape_rounding(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "pano.jpg", (3000, 1001))
    app.compute(base(tmp_path, size="300", suffix=""))
    # 1001 * 300 / 3000 = 100.1 -> 100
    assert Image.open(tmp_path / "thumbnails" / "pano.jpg").size == (300, 100)


def test_bad_tag_and_format(tmp_path):
    make_test_image(tmp_path / "a.jpg")
    with pytest.raises(InputError, match="cannot contain"):
        app.compute(base(tmp_path, suffix="/../x"))
    with pytest.raises(InputError, match="Longest side"):
        app.compute(base(tmp_path, size="abc"))
    with pytest.raises(InputError, match="format"):
        app.compute(base(tmp_path, format="GIF"))
