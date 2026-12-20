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


def test_16_bit_grey_picture_keeps_its_tones(tmp_path):
    """A 16-bit greyscale PNG used to come out white: mid grey 32768 of 65535 must become about 128 of 255."""
    from PIL import Image

    img = Image.new("I;16", (40, 40), 32768)
    img.save(tmp_path / "grey16.png")
    assert Image.open(tmp_path / "grey16.png").mode in core_modes()
    r = app.compute({"files": str(tmp_path / "grey16.png"), "folder": "", "sizes": "32", "shape": "Pad to square",
                     "out": ""})
    assert r.items[0] == ("Icons made", "1 of 1")
    px = Image.open(tmp_path / "grey16.ico").convert("RGBA").getpixel((16, 16))
    assert 126 <= px[0] <= 130 and px[0] == px[1] == px[2] and px[3] == 255
    with pytest.raises(InputError, match="8 to 256"):
        app.compute({"files": str(tmp_path / "grey16.png"), "folder": "", "sizes": "1024", "shape": "Pad to square",
                     "out": ""})


def core_modes():
    return ("I;16", "I;16B", "I;16L", "I")


def test_folder_scan_does_not_follow_links(tmp_path):
    """A link (or Windows junction) inside the chosen folder must not be followed out of it."""
    import os

    pics, outside = tmp_path / "pics", tmp_path / "outside"
    pics.mkdir()
    outside.mkdir()
    make_test_image(pics / "logo.png", (48, 48), mode="RGBA")
    make_test_image(outside / "secret.png", (48, 48), mode="RGBA")
    try:
        os.symlink(outside / "secret.png", pics / "linked.png")
        os.symlink(outside, pics / "linked folder", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    r = app.compute({"files": "", "folder": str(pics), "sizes": "16 32", "shape": "Pad to square", "out": ""})
    assert r.items[0] == ("Icons made", "1 of 1") and [row[0] for row in r.rows] == ["logo.png"]
    assert not (outside / "icons").exists() and not (pics / "icons" / "linked.ico").exists()
