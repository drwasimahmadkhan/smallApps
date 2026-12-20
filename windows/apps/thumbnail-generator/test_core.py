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


def test_16bit_grey_and_sideways_photo(tmp_path):
    """A 16-bit grey scan used to be skipped with 'image has wrong mode'; a sideways photo is turned upright."""
    import numpy as np
    from PIL import Image

    ramp = (np.arange(400 * 200).reshape(200, 400) % 400 * 160).astype(np.uint16)  # 0 .. 63840 across
    Image.fromarray(ramp).save(tmp_path / "scan.png")
    assert Image.open(tmp_path / "scan.png").mode == "I;16"
    make_test_image(tmp_path / "side.jpg", (120, 80), exif_orientation=6, gps=True)
    r = app.compute(base(tmp_path, recursive=False))
    assert r.items[0] == ("Thumbnails", "2 of 2")
    scan = Image.open(tmp_path / "thumbnails" / "scan_thumb.jpg")
    assert scan.size == (100, 50) and scan.mode == "L"
    # 8-bit grey: the left edge stays dark, the right edge light (not clipped to white everywhere)
    assert scan.getpixel((1, 25)) < 30 and scan.getpixel((98, 25)) > 220
    side = Image.open(tmp_path / "thumbnails" / "side_thumb.jpg")
    assert side.size == (67, 100)  # 80x120 upright, 80*100/120 = 66.7 -> 67
    assert 0x8825 not in side.getexif()  # no GPS copied into the thumbnail
    png = app.compute(base(tmp_path, recursive=False, format="PNG", out=str(tmp_path / "p")))
    assert png.items[0][1] == "2 of 2" and Image.open(tmp_path / "p" / "scan_thumb.png").mode == "I;16"


def test_chosen_folder_inside_source_is_not_rescanned(tmp_path):
    from PIL import Image

    for d in ("a", "b"):
        (tmp_path / d).mkdir()
        make_test_image(tmp_path / d / "same.jpg", (200, 100))
    v = base(tmp_path, out=str(tmp_path / "mine"))
    r = app.compute(v)
    assert [row[0] for row in r.rows] == [str(Path("a") / "same.jpg"), str(Path("b") / "same.jpg")]
    assert [row[1] for row in r.rows] == ["same_thumb.jpg", "same_thumb (2).jpg"]  # nothing overwritten
    again = app.compute(v)
    assert again.items[0] == ("Thumbnails", "2 of 2")  # the two thumbnails in "mine" were not picked up
    assert len(list((tmp_path / "mine").iterdir())) == 4
    assert Image.open(tmp_path / "mine" / "same_thumb (2).jpg").size == (100, 50)
    (tmp_path / "f.txt").write_text("x")
    with pytest.raises(InputError, match="is a file"):
        app.compute(base(tmp_path, out=str(tmp_path / "f.txt")))
