from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def link_folder(target, link):
    """A Windows junction (what the apps must not follow; needs no admin rights) or, elsewhere, a symlink."""
    import os
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
        return
    try:
        os.symlink(target, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow folder links")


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
    assert "resized (2)" in r2.items[2][1]


def test_bad_file_is_skipped(tmp_path):
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"nope")
    make_test_image(tmp_path / "ok.jpg")
    r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "mode": core.MODES[4], "width": "",
                     "height": "", "percent": "50", "upscale": False, "format": "Same as original",
                     "quality": "90", "out": str(tmp_path / "o")})
    assert r.items[0][1] == "1 of 2" and any("Skipped" in row[1] for row in r.rows)
    assert r.items[1] == ("Skipped", "1")
    assert r.note == ""
    with pytest.raises(InputError):
        app.compute({"files": "", "folder": "", "recursive": False, "mode": core.MODES[4], "width": "",
                     "height": "", "percent": "50", "upscale": False, "format": "JPG", "quality": "90", "out": ""})


def test_more_sizes_by_hand():
    m = core.MODES
    # 3000x2000 set height 500 -> 750x500; fit 800x800 -> 800x533 (533.33 rounds down)
    assert core.new_size(3000, 2000, m[3], 0, 500, 0, False) == (750, 500)
    assert core.new_size(3000, 2000, m[0], 800, 800, 0, False) == (800, 533)
    # 150% without permission to enlarge stays the same; with it 300x200 -> 450x300
    assert core.new_size(300, 200, m[4], 0, 0, 150, False) == (300, 200)
    assert core.new_size(300, 200, m[4], 0, 0, 150, True) == (450, 300)
    # a 1x1000 sliver at 1% keeps at least 1 pixel
    assert core.new_size(1, 1000, m[4], 0, 0, 1, False) == (1, 10)
    with pytest.raises(ValueError, match="too large"):
        core.new_size(20000, 20000, m[4], 0, 0, 1000, True)


def test_fill_small_image_without_upscale_keeps_ratio(tmp_path):
    from PIL import Image

    img = Image.new("RGB", (100, 80))
    out = core.resize(img, core.MODES[1], 200, 100, 0, False)
    assert out.size == (100, 50)  # 2:1 target shape, shrunk to fit inside 100x80
    out = core.resize(img, core.MODES[1], 200, 100, 0, True)
    assert out.size == (200, 100)


def test_bad_numbers_refused(tmp_path):
    make_test_image(tmp_path / "a.jpg")
    v = {"files": "", "folder": str(tmp_path), "recursive": False, "mode": core.MODES[0], "width": "0",
         "height": "100", "percent": "", "upscale": False, "format": "JPG", "quality": "90", "out": ""}
    with pytest.raises(InputError, match="Width must be at least 1"):
        app.compute(v)
    with pytest.raises(InputError, match="valid number"):
        app.compute({**v, "width": "abc"})
    with pytest.raises(InputError, match="Percent"):
        app.compute({**v, "mode": core.MODES[4], "percent": "0"})


def test_note_when_small_images_not_enlarged(tmp_path):
    make_test_image(tmp_path / "tiny.png", (40, 30))
    v = {"files": "", "folder": str(tmp_path), "recursive": False, "mode": core.MODES[2], "width": "400",
         "height": "", "percent": "", "upscale": False, "format": "Same as original", "quality": "90", "out": ""}
    r = app.compute(v)
    assert r.rows[0][2] == "40×30" and r.note.startswith("1 image(s)")
    r = app.compute({**v, "upscale": True})
    assert r.rows[0][2] == "400×300" and r.note == ""


def _v(tmp_path, **kw):
    v = {"files": "", "folder": str(tmp_path), "recursive": False, "mode": core.MODES[4], "width": "", "height": "",
         "percent": "50", "upscale": False, "format": "Same as original", "quality": "90", "out": str(tmp_path / "o")}
    v.update(kw)
    return v


def test_big_endian_16_bit_tiff_resized_like_little_endian(tmp_path):
    import numpy as np
    from PIL import Image

    # left half 1028 (= 4 x 257), right half 59881 (= 233 x 257); 16x4 halved to 8x2
    a = np.array([[1028] * 8 + [59881] * 8] * 4, dtype=np.uint16)
    Image.frombytes("I;16B", (16, 4), a.astype(">u2").tobytes()).save(tmp_path / "be.tif")
    Image.fromarray(a).save(tmp_path / "le.tif")
    app.compute(_v(tmp_path))
    be, le = Image.open(tmp_path / "o" / "be.tif"), Image.open(tmp_path / "o" / "le.tif")
    assert be.mode == le.mode == "I;16" and be.size == (8, 2)  # before the fix: white RGB
    assert be.get_flattened_data() == le.get_flattened_data()
    row = be.get_flattened_data()[:8]
    assert row[0] == 1028 and row[7] == 59881  # far from the edge between the halves nothing is mixed in
    app.compute(_v(tmp_path, format="BMP", out=str(tmp_path / "b")))
    px = list(Image.open(tmp_path / "b" / "be.bmp").tobytes())
    assert px[0] == 4 and px[7] == 233  # 1028 * 255 / 65535 = 4, 59881 * 255 / 65535 = 233


def test_recursive_skips_links_and_earlier_resized_folders(tmp_path):
    import os

    make_test_image(tmp_path / "a.jpg", (40, 40))
    outside = tmp_path.parent / (tmp_path.name + "_other")
    outside.mkdir()
    make_test_image(outside / "x.jpg", (40, 40))
    link_folder(outside, tmp_path / "shortcut")
    v = _v(tmp_path, recursive=True, out="")
    assert app.compute(v).items[0] == ("Images resized", "1 of 1")
    r = app.compute(v)  # the 'resized' folder from the first run is not resized again
    assert r.items[0] == ("Images resized", "1 of 1") and "not searched" in r.note
    with pytest.raises(InputError, match="format"):
        app.compute(_v(tmp_path, format="GIF"))
