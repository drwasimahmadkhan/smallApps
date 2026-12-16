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
    for s in ("", "abc", "4", "512", "16.5"):
        with pytest.raises(InputError):
            core.parse_sizes(s)
    assert core.parse_sizes("256, 16 16 ,32") == [16, 32, 256]


def test_crop_middle_and_small_source(tmp_path):
    from PIL import Image

    img = Image.new("RGBA", (90, 30), (0, 0, 255, 255))
    img.paste((255, 0, 0, 255), (30, 0, 60, 30))  # red middle third
    img.save(tmp_path / "bar.png")
    r = app.compute({"files": str(tmp_path / "bar.png"), "folder": "", "sizes": "16 64",
                     "shape": "Crop the middle", "out": ""})
    ico = Image.open(tmp_path / "bar.ico")
    ico.size = (64, 64)
    px = ico.convert("RGBA").getpixel((32, 32))
    assert px[:3] == (255, 0, 0)  # cropping keeps the red middle
    assert r.rows[0][2].startswith("30px source (enlarged")
    assert "enlarged" in r.note


def test_folder_goes_to_icons_and_bad_files_skipped(tmp_path):
    make_test_image(tmp_path / "a.png", (64, 64), mode="RGBA")
    (tmp_path / "b.png").write_bytes(b"not a png")
    r = app.compute({"files": "", "folder": str(tmp_path), "sizes": "32", "shape": "Pad to square", "out": ""})
    assert r.items[0] == ("Icons made", "1 of 2")
    assert (tmp_path / "icons" / "a.ico").exists()
    with pytest.raises(InputError, match="non-square"):
        app.compute({"files": "", "folder": str(tmp_path), "sizes": "32", "shape": "Stretch", "out": ""})
