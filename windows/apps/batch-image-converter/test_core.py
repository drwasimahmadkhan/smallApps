from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_convert_formats(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "a.png", (60, 40), mode="RGBA")
    make_test_image(tmp_path / "b.jpg", (60, 40), exif_orientation=6)
    for fmt, ext in [("WebP", ".webp"), ("PNG", ".png"), ("JPG", ".jpg"), ("TIFF", ".tif"), ("BMP", ".bmp")]:
        r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "format": fmt, "quality": "80",
                         "keep": True, "out": str(tmp_path / fmt)})
        assert r.items[0][1] == "2 of 2"
        names = sorted(p.name for p in (tmp_path / fmt).iterdir())
        assert names == ["a" + ext, "b" + ext]
    b = Image.open(tmp_path / "PNG" / "b.png")
    assert b.size == (40, 60) and b.getexif().get(0x0112) == 1 and b.getexif().get(0x0110) == "TestCam"
    assert Image.open(tmp_path / "PNG" / "a.png").mode == "RGBA"


def test_drop_metadata(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "b.jpg", gps=True)
    app.compute({"files": str(tmp_path / "b.jpg"), "folder": "", "recursive": False, "format": "WebP",
                 "quality": "80", "keep": False, "out": str(tmp_path / "o")})
    assert not Image.open(tmp_path / "o" / "b.webp").getexif()


def base(tmp_path, **kw):
    return {"files": "", "folder": str(tmp_path), "recursive": False, "format": "JPG", "quality": "90",
            "keep": True, "out": str(tmp_path / "out"), **kw}


def test_16_bit_png_is_scaled_not_clipped(tmp_path):
    import numpy as np
    from PIL import Image

    a = np.array([[0, 32896, 65535, 16448]], dtype=np.uint16)  # 0%, 50%, 100%, 25% of full scale
    Image.fromarray(a).save(tmp_path / "deep.png")
    app.compute(base(tmp_path, format="BMP"))
    px = list(Image.open(tmp_path / "out" / "deep.bmp").convert("L").tobytes())
    assert px == [0, 128, 255, 64]  # v * 255 / 65535: 32896 -> 128, 16448 -> 64


def test_bad_inputs_and_skipped_files(tmp_path):
    with pytest.raises(InputError, match="Choose some images"):
        app.compute(base(tmp_path, folder=""))
    make_test_image(tmp_path / "ok.png")
    (tmp_path / "broken.jpg").write_bytes(b"not an image")
    with pytest.raises(InputError, match="quality"):
        app.compute(base(tmp_path, quality="5"))
    with pytest.raises(InputError, match="format"):
        app.compute(base(tmp_path, format="GIF"))
    r = app.compute(base(tmp_path))
    assert r.items[0] == ("Images converted", "1 of 2")
    assert r.rows[0][1].startswith("Skipped")  # broken.jpg sorts first
