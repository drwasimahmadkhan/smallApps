from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_two_colours(tmp_path):
    from PIL import Image

    img = Image.new("RGB", (100, 100), (255, 0, 0))
    img.paste((0, 0, 255), (0, 0, 100, 25))
    img.save(tmp_path / "flag.png")
    r = app.compute({"file": str(tmp_path / "flag.png"), "count": "4"})
    assert r.rows[0][0] == "#ff0000" and r.rows[0][2] == "75.0%"
    assert r.rows[1][0] == "#0000ff"


def test_transparent_ignored(tmp_path):
    from PIL import Image

    img = Image.new("RGBA", (50, 50), (0, 0, 0, 0))
    img.paste((0, 200, 0, 255), (0, 0, 10, 10))
    img.save(tmp_path / "t.png")
    r = app.compute({"file": str(tmp_path / "t.png"), "count": "3"})
    assert r.rows[0][0] == "#00c800" and r.rows[0][2] == "100.0%"
    Image.new("RGBA", (5, 5), (0, 0, 0, 0)).save(tmp_path / "empty.png")
    with pytest.raises(InputError):
        app.compute({"file": str(tmp_path / "empty.png"), "count": "3"})


def test_ignore_white_background(tmp_path):
    from PIL import Image

    img = Image.new("RGB", (100, 100), (255, 255, 255))
    img.paste((30, 144, 255), (0, 0, 20, 20))  # 4% blue logo on white
    img.save(tmp_path / "logo.png")
    r = app.compute({"file": str(tmp_path / "logo.png"), "count": "3", "ignore_bw": False})
    assert r.rows[0][0] == "#ffffff" and r.rows[0][2] == "96.0%"
    r = app.compute({"file": str(tmp_path / "logo.png"), "count": "3", "ignore_bw": True})
    assert r.rows[0][:3] == ["#1e90ff", "rgb(30, 144, 255)", "100.0%"]
    assert "--color-1: #1e90ff;" in r.text


def test_text_contrast_by_hand():
    # white bg: luminance 1 -> black text; navy (0,0,128): luminance ~0.016 -> white text
    assert core.text_on((255, 255, 255)) == "black"
    assert core.text_on((0, 0, 128)) == "white"
    # mid grey #777777: luminance 0.184 > 0.179 -> black is (just) the better choice
    assert core.text_on((0x77, 0x77, 0x77)) == "black"
    assert core.text_on((0x75, 0x75, 0x75)) == "white"  # 0.178


def test_bad_inputs(tmp_path):
    from PIL import Image

    Image.new("RGB", (4, 4), "white").save(tmp_path / "w.png")
    with pytest.raises(InputError, match="only white"):
        app.compute({"file": str(tmp_path / "w.png"), "count": "3", "ignore_bw": True})
    with pytest.raises(InputError, match="at least 2"):
        app.compute({"file": str(tmp_path / "w.png"), "count": "1"})
    with pytest.raises(InputError, match="Choose the image"):
        app.compute({"file": "", "count": "3"})
    (tmp_path / "x.png").write_bytes(b"no")
    with pytest.raises(InputError, match="x.png"):
        app.compute({"file": str(tmp_path / "x.png"), "count": "3"})


def test_three_colours_by_hand_and_16_bit_grey(tmp_path):
    from PIL import Image

    img = Image.new("RGB", (10, 10), (0x33, 0x66, 0x99))      # 50 pixels stay blue-grey
    img.paste((0xff, 0xcc, 0x00), (0, 0, 10, 3))               # 30 pixels yellow
    img.paste((0, 0, 0), (0, 3, 10, 5))                         # 20 pixels black
    img.save(tmp_path / "three.png")
    r = app.compute({"file": str(tmp_path / "three.png"), "count": "3"})
    assert [(row[0], row[2]) for row in r.rows] == [("#336699", "50.0%"), ("#ffcc00", "30.0%"), ("#000000", "20.0%")]
    r = app.compute({"file": str(tmp_path / "three.png"), "count": "3", "ignore_bw": True})
    assert [(row[0], row[2]) for row in r.rows] == [("#336699", "62.5%"), ("#ffcc00", "37.5%")]  # 50/80, 30/80
    # a 16-bit grey PNG at 30000 of 65535 is 30000 * 255 / 65535 = 116.7 -> about #747474, not white
    Image.new("I;16", (20, 20), 30000).save(tmp_path / "grey16.png")
    r = app.compute({"file": str(tmp_path / "grey16.png"), "count": "2"})
    assert r.rows[0][0] in ("#747474", "#757575")
