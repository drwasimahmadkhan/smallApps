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


def test_square_padding_by_hand():
    from PIL import Image

    # 200x100 with a 10 px border -> 220x120, then pad the height by 100 -> 220x220 (50 top, 50 bottom extra)
    assert core.padding(200, 100, 10, core.SHAPES[1]) == (10, 60, 10, 60)
    assert core.padding(101, 100, 0, core.SHAPES[1]) == (0, 0, 0, 1)  # odd extra goes to the bottom
    out = core.add_border_image(Image.new("RGB", (200, 100), "red"), 10, "pixels", (0, 0, 255), core.SHAPES[1])
    assert out.size == (220, 220) and out.getpixel((110, 59)) == (0, 0, 255) and out.getpixel((110, 60)) == (255, 0, 0)


def test_percent_rounding_and_transparency():
    from PIL import Image

    img = Image.new("RGBA", (333, 1000), (0, 0, 0, 0))
    out = core.add_border_image(img, 3, "% of shorter side", (255, 255, 255))
    assert out.size == (333 + 20, 1000 + 20)  # 3% of 333 = 9.99 -> 10 px each side
    assert out.getpixel((0, 0)) == (255, 255, 255, 255) and out.getpixel((50, 50))[3] == 0
    assert core.border_px(img, 0.6, "pixels") == 1


def test_bad_inputs(tmp_path):
    make_test_image(tmp_path / "a.jpg")
    base = {"files": "", "folder": str(tmp_path), "recursive": False, "size": "10", "unit": "pixels",
            "color": "white", "out": str(tmp_path / "o")}
    with pytest.raises(InputError, match="whole number"):
        app.compute({**base, "size": "2.5"})
    with pytest.raises(InputError, match="at most 50"):
        app.compute({**base, "unit": "% of shorter side", "size": "80"})
    with pytest.raises(InputError, match="Colour"):
        app.compute({**base, "color": ""})
    assert core.parse_color("Cream") == (255, 253, 208)


def test_keeps_date_taken_and_16_bit_grey(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "p.jpg", (120, 80), exif_orientation=6, taken="2024:05:06 07:08:09")
    base = {"files": str(tmp_path / "p.jpg"), "folder": "", "recursive": False, "size": "5", "unit": "pixels",
            "color": "black", "out": str(tmp_path / "o")}
    app.compute(base)
    out = Image.open(tmp_path / "o" / "p.jpg")
    assert out.size == (80 + 10, 120 + 10)                 # turned upright, then 5 px each side
    ex = out.getexif()
    assert ex.get_ifd(0x8769).get(0x9003) == "2024:05:06 07:08:09" and ex.get(0x0112) == 1
    Image.new("I;16", (20, 10), 30000).save(tmp_path / "g16.png")
    app.compute({**base, "files": str(tmp_path / "g16.png"), "out": str(tmp_path / "g")})
    px = Image.open(tmp_path / "g" / "g16.png").convert("RGB").getpixel((10, 10))
    assert 115 <= px[0] <= 117  # 30000 * 255 / 65535 = 116.7, was clipped to 255 (white)
