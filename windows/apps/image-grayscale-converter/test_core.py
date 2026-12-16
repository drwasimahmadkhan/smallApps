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


def test_luma_and_threshold_by_hand():
    from PIL import Image

    img = Image.new("RGB", (3, 1))
    img.putpixel((0, 0), (200, 30, 30))   # 0.299*200 + 0.587*30 + 0.114*30 = 80.83 -> 81
    img.putpixel((1, 0), (0, 255, 0))     # 0.587*255 = 149.7 -> 150
    img.putpixel((2, 0), (255, 255, 255))  # 255
    g = core.convert_image(img, core.STYLES[0])
    assert list(g.tobytes()) == [81, 150, 255]
    bw = core.convert_image(img, core.STYLES[1], threshold=150)
    assert list(bw.tobytes()) == [0, 255, 255]  # 150 >= 150 -> white
    bw = core.convert_image(img, core.STYLES[1], threshold=151)
    assert list(bw.tobytes()) == [0, 0, 255]


def test_autocontrast_and_16_bit():
    import numpy as np
    from PIL import Image

    faded = Image.new("L", (2, 1))
    faded.putpixel((0, 0), 100)
    faded.putpixel((1, 0), 150)
    assert list(core.convert_image(faded, core.STYLES[0], autocontrast=True).tobytes()) == [0, 255]
    deep = Image.fromarray(np.array([[0, 32896, 65535]], dtype=np.uint16))
    assert list(core.convert_image(deep, core.STYLES[0]).tobytes()) == [0, 128, 255]


def test_bad_inputs(tmp_path):
    make_test_image(tmp_path / "a.jpg")
    base = {"files": "", "folder": str(tmp_path), "recursive": False, "style": core.STYLES[1], "threshold": "0",
            "out": str(tmp_path / "o")}
    with pytest.raises(InputError, match="Threshold"):
        app.compute(base)
    r = app.compute({**base, "style": core.STYLES[0], "threshold": ""})  # threshold unused for grayscale
    assert r.items[0] == ("Images converted", "1 of 1")
    with pytest.raises(InputError, match="style"):
        app.compute({**base, "style": "Negative"})


def test_phone_photo_keeps_date_and_turns_upright(tmp_path):
    from PIL import Image

    # stored 120×80 with "rotate 90°" in EXIF and a date taken: shown 80×120 on screen
    make_test_image(tmp_path / "phone.jpg", (120, 80), exif_orientation=6, taken="2025:01:02 03:04:05")
    app.compute({"files": str(tmp_path / "phone.jpg"), "folder": "", "recursive": False, "style": core.STYLES[0],
                 "threshold": "128", "out": str(tmp_path / "o")})
    out = Image.open(tmp_path / "o" / "phone.jpg")
    ex = out.getexif()
    assert out.size == (80, 120) and ex.get(0x0112) is None  # upright, no second rotation in viewers
    assert ex.get_ifd(0x8769).get(0x9003) == "2025:01:02 03:04:05"  # date taken kept for photo albums
    assert ex.get(0x0110) == "TestCam"
