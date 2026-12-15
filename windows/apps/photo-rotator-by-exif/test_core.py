from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_fix_only_sideways(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "side.jpg", (120, 80), exif_orientation=6)
    make_test_image(tmp_path / "ok.jpg", (120, 80))
    r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "quality": "95", "out": ""})
    assert r.items[0][1] == "1 of 2"
    fixed = Image.open(tmp_path / "upright" / "side.jpg")
    assert fixed.size == (80, 120) and fixed.getexif().get(0x0112) == 1 and fixed.getexif().get(0x0110) == "TestCam"
    assert not (tmp_path / "upright" / "ok.jpg").exists()


def test_nothing_to_do(tmp_path):
    make_test_image(tmp_path / "ok.png")
    r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "quality": "95", "out": ""})
    assert "already upright" in r.note and not (tmp_path / "upright").exists()
