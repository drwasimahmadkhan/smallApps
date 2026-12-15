from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_sizes():
    m = core.MODES
    assert core.new_size(4000, 3000, m[0], 1920, 1080, 0, False) == (1440, 1080)
    assert core.new_size(400, 300, m[0], 1920, 1080, 0, False) == (400, 300)
    assert core.new_size(400, 300, m[0], 1920, 1080, 0, True) == (1440, 1080)
    assert core.new_size(1000, 500, m[2], 200, 0, 0, False) == (200, 100)
    assert core.new_size(1000, 500, m[4], 0, 0, 25, False) == (250, 125)


def test_batch(tmp_path):
    a = make_test_image(tmp_path / "a.jpg", (400, 200))
    b = make_test_image(tmp_path / "b.png", (100, 300), mode="RGBA")
    (tmp_path / "notes.txt").write_text("x")
    v = {"files": "", "folder": str(tmp_path), "recursive": False, "mode": core.MODES[1], "width": "50",
         "height": "50", "percent": "", "upscale": False, "format": "JPG", "quality": "85", "out": ""}
    r = app.compute(v)
    out = tmp_path / "resized"
    from PIL import Image

    assert sorted(p.name for p in out.iterdir()) == ["a.jpg", "b.jpg"]
    assert Image.open(out / "b.jpg").size == (50, 50) and Image.open(out / "b.jpg").mode == "RGB"
    assert a.exists() and b.exists()
    r2 = app.compute(v)
    assert "resized (2)" in r2.items[1][1]


def test_bad_file_is_skipped(tmp_path):
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"nope")
    make_test_image(tmp_path / "ok.jpg")
    r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "mode": core.MODES[4], "width": "",
                     "height": "", "percent": "50", "upscale": False, "format": "Same as original",
                     "quality": "90", "out": str(tmp_path / "o")})
    assert r.items[0][1] == "1 of 2" and any("Skipped" in row[1] for row in r.rows)
    with pytest.raises(InputError):
        app.compute({"files": "", "folder": "", "recursive": False, "mode": core.MODES[4], "width": "",
                     "height": "", "percent": "50", "upscale": False, "format": "JPG", "quality": "90", "out": ""})
