from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def args(tmp_path, mode):
    return {"files": "", "folder": str(tmp_path), "recursive": False, "mode": mode, "out": str(tmp_path / "out")}


def test_remove_everything_keeps_pixels_and_orientation(tmp_path):
    from PIL import Image

    src = make_test_image(tmp_path / "p.jpg", (90, 60), exif_orientation=6, gps=True)
    r = app.compute(args(tmp_path, core.MODES[0]))
    out = tmp_path / "out" / "p.jpg"
    ex = Image.open(out).getexif()
    assert ex.get(0x0112) == 6 and 0x8825 not in ex and 0x0110 not in ex
    assert Image.open(out).tobytes() == Image.open(src).tobytes()
    assert "camera details" in r.rows[0][2]
    assert src.read_bytes() != out.read_bytes() and Image.open(src).getexif().get(0x0110) == "TestCam"


def test_location_only(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "p.jpg", gps=True)
    make_test_image(tmp_path / "q.png", gps=True)
    r = app.compute(args(tmp_path, core.MODES[1]))
    for name in ("p.jpg", "q.png"):
        ex = Image.open(tmp_path / "out" / name).getexif()
        assert 0x8825 not in ex and ex.get(0x0110) == "TestCam"
    assert [row[2] for row in r.rows] == ["location", "location"]


def test_png_everything(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "q.png", exif_orientation=6, gps=True)
    app.compute(args(tmp_path, core.MODES[0]))
    img = Image.open(tmp_path / "out" / "q.png")
    assert not img.getexif() and img.size == (80, 120)


def test_damaged(tmp_path):
    (tmp_path / "x.jpg").write_bytes(b"\xff\xd8\xff\xe1\x00")
    r = app.compute(args(tmp_path, core.MODES[0]))
    assert r.items[0][1] == "0 of 1" and "Skipped" in r.rows[0][1]


def test_tiff_report_and_location_only_keeps_camera(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "t.tif", exif_orientation=6, gps=True)
    make_test_image(tmp_path / "plain.png")  # no metadata at all
    r = app.compute(args(tmp_path, core.MODES[1]))
    assert r.items[:2] == [("Photos cleaned", "2 of 2"), ("Had a location", "1")]
    assert [row[2] for row in r.rows] == ["nothing found", "location"]
    out = Image.open(tmp_path / "out" / "t.tif")
    ex = out.getexif()
    assert out.size == (80, 120) and ex.get(0x0110) == "TestCam" and not ex.get_ifd(0x8825)
    assert ex.get_ifd(0x8769).get(0x9003) == "2024:05:06 07:08:09"


def test_jpg_location_only_is_lossless(tmp_path):
    from PIL import Image

    src = make_test_image(tmp_path / "p.jpg", (64, 48), gps=True)
    dest, removed = core.clean_file(src, tmp_path, core.MODES[1])
    assert removed == ["location"] and dest.name == "p (2).jpg"  # never overwrites the original
    assert Image.open(dest).tobytes() == Image.open(src).tobytes()
    assert src.read_bytes().endswith(dest.read_bytes()[-200:])  # picture data copied byte for byte


def test_bad_mode_and_not_a_jpg(tmp_path):
    make_test_image(tmp_path / "p.jpg")
    with pytest.raises(InputError, match="what to remove"):
        app.compute(args(tmp_path, "Remove nothing"))
    with pytest.raises(ValueError, match="not a JPG"):
        core.clean_jpeg(b"PNG....", core.MODES[0])
    with pytest.raises(InputError, match="Choose some images"):
        app.compute({**args(tmp_path, core.MODES[0]), "folder": ""})
