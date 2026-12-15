from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_read_gps(tmp_path):
    make_test_image(tmp_path / "p.jpg", (120, 80), gps=True)
    r = app.compute({"file": str(tmp_path / "p.jpg")})
    d = dict(r.items)
    assert d["Pixels"] == "120 × 80" and d["Location"] == "31.500000, 74.333333"
    assert d["Taken"] == "2024:05:06 07:08:09" and d["Camera"] == "TestCam"
    assert "location" in r.note
    assert ["Location", "GPSLatitudeRef", "N"] in r.rows


def test_no_exif_and_south(tmp_path):
    make_test_image(tmp_path / "p.png")
    assert "No EXIF" in app.compute({"file": str(tmp_path / "p.png")}).note
    assert core.dms_to_deg((33, 52, 4.8), "S") == pytest.approx(-33.868)


def test_bad_file(tmp_path):
    (tmp_path / "x.jpg").write_text("x")
    with pytest.raises(InputError):
        app.compute({"file": str(tmp_path / "x.jpg")})
