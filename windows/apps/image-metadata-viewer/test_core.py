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
    assert d["Taken"] == "2024-05-06 07:08:09" and d["Camera"] == "TestCam"
    assert "location" in r.note
    assert ["Location", "GPSLatitudeRef", "N"] in r.rows


def test_no_exif_and_south(tmp_path):
    make_test_image(tmp_path / "p.png")
    assert "No EXIF" in app.compute({"file": str(tmp_path / "p.png")}).note
    assert core.dms_to_deg((33, 52, 4.8), "S") == pytest.approx(-33.868)


def test_bad_file(tmp_path):
    (tmp_path / "x.jpg").write_text("x")
    with pytest.raises(InputError, match="not a readable image"):
        app.compute({"file": str(tmp_path / "x.jpg")})
    (tmp_path / "e.jpg").write_bytes(b"")
    with pytest.raises(InputError, match="empty"):
        app.compute({"file": str(tmp_path / "e.jpg")})
    (tmp_path / "notes.txt").write_text("x")
    with pytest.raises(InputError, match="not a JPG/JPEG"):
        app.compute({"file": str(tmp_path / "notes.txt")})


def test_altitude_south_west_and_csv(tmp_path):
    from PIL import Image

    ex = Image.Exif()
    ex[0x0110] = "Phone"
    ex.get_ifd(0x8825).update({1: "S", 2: (33.0, 52.0, 4.8), 3: "W", 4: (70.0, 30.0, 0.0), 5: b"\x00", 6: 2240.4})
    Image.new("RGB", (10, 10)).save(tmp_path / "andes.jpg", exif=ex.tobytes())
    r = app.compute({"file": str(tmp_path / "andes.jpg"), "maker": False, "csv": str(tmp_path / "out.csv")})
    d = dict(r.items)
    # 33 + 52/60 + 4.8/3600 = 33.868; 70 + 30/60 = 70.5
    assert d["Location"] == "-33.868000, -70.500000" and d["Altitude"] == "2240 m"
    text = (tmp_path / "out.csv").read_text(encoding="utf-8-sig")
    assert "File,Location,\"-33.868000, -70.500000\"" in text and "Saved to" in r.note


def test_zero_over_zero_gps_is_ignored():
    assert core.dms_to_deg((float("nan"), 0, 0), "N") is None
    assert core.dms_to_deg(("x", 0, 0), "N") is None
    assert core.clean(float("nan")) == "—"
    assert core.dms_to_deg((10, 30, 0), "E") == 10.5


def test_csv_does_not_let_excel_run_text_from_the_photo(tmp_path):
    from PIL import Image

    ex = Image.Exif()
    ex[0x010E] = '=HYPERLINK("http://example.invalid","click")'  # ImageDescription written by someone else
    ex[0x010F] = "Canon\x00"
    Image.new("RGB", (100, 50)).save(tmp_path / "trap.jpg", exif=ex.tobytes())
    r = app.compute({"file": str(tmp_path / "trap.jpg"), "maker": False, "csv": str(tmp_path / "trap")})
    text = (tmp_path / "trap.csv").read_text(encoding="utf-8-sig")
    assert "'=HYPERLINK" in text and ",=HYPERLINK" not in text
    assert ["Image", "Make", "Canon"] in r.rows  # trailing NUL removed
    # 100 x 50 = 5,000 pixels = 0.005 MP, not a misleading "0.0"
    assert dict(r.items)["Megapixels"] == "0.005"
    assert core.cell("-33.868000, -70.500000") == "-33.868000, -70.500000" and core.cell("-5 m") == "-5 m"
    assert core.cell("+92 300") == "'+92 300"


def test_very_large_picture_header_is_still_read(tmp_path):
    """Pillow refuses to open pictures over about 179 megapixels; the viewer only reads the header."""
    from PIL import Image

    big = tmp_path / "huge.png"
    Image.new("1", (20000, 20000)).save(big)  # 400 MP, tiny on disk
    r = app.compute({"file": str(big)})
    assert dict(r.items)["Pixels"] == "20000 × 20000" and dict(r.items)["Megapixels"] == "400.0"
    assert Image.MAX_IMAGE_PIXELS is not None  # the guard is back on afterwards
    with pytest.raises(InputError, match="not a readable image"):
        (tmp_path / "half.png").write_bytes(big.read_bytes()[:30])
        app.compute({"file": str(tmp_path / "half.png")})


def test_orientation_is_explained(tmp_path):
    """EXIF orientation 6 means the stored picture must be turned 90 degrees clockwise to be upright."""
    from PIL import Image

    ex = Image.Exif()
    ex[0x0112] = 6
    ex[0x0132] = "2025:01:02 03:04:05"
    Image.new("RGB", (40, 30)).save(tmp_path / "turned.jpg", exif=ex.tobytes())
    r = app.compute({"file": str(tmp_path / "turned.jpg")})
    d = dict(r.items)
    assert d["Orientation"] == "6: rotate 90° clockwise to view (upright 30 × 40)"
    assert d["Date in file"] == "2025-01-02 03:04:05" and d["Pixels"] == "40 × 30"
    assert ["Image", "Orientation", "6"] in r.rows
    assert core.exif_time("not a date") == "not a date"
