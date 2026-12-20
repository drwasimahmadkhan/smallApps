from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def run(tmp_path, **kw):
    v = {"files": "", "folder": str(tmp_path / "in"), "recursive": False, "kind": "Text", "text": "© Ali",
         "logo": "", "position": "Bottom right", "size": "25", "opacity": "100", "margin": "3",
         "colour": "White", "out": str(tmp_path / "out")}
    v.update(kw)
    return app.compute(v)


def test_positions_by_hand():
    # 1000×800 photo, 200×50 mark, 30 px margin
    assert core.place(1000, 800, 200, 50, "Bottom right", 30) == (770, 720)
    assert core.place(1000, 800, 200, 50, "Top left", 30) == (30, 30)
    assert core.place(1000, 800, 200, 50, "Bottom left", 30) == (30, 720)
    assert core.place(1000, 800, 200, 50, "Centre", 30) == (400, 375)
    spots = core.tile_spots(400, 300, 100, 20)
    assert len(spots) >= 12 and min(y for _, y in spots) < 30 and max(y for _, y in spots) > 250


def test_text_watermark_lands_in_the_corner(tmp_path):
    from PIL import Image

    (tmp_path / "in").mkdir()
    make_test_image(tmp_path / "in" / "dark.png", (400, 300), color=(0, 0, 0))
    r = run(tmp_path)
    assert r.items[0] == ("Photos watermarked", "1 of 1") and r.items[1] == ("Watermark", '"© Ali"')
    out = Image.open(tmp_path / "out" / "dark.png").convert("L")
    corner = out.crop((300, 200, 400, 300))  # 25% of 400 = 100 px wide, at the bottom right
    assert corner.getextrema()[1] >= 250  # white text drawn there
    assert out.crop((0, 0, 280, 200)).getextrema() == (0, 0)  # rest untouched
    mark_box = out.point(lambda v: 255 if v > 0 else 0).getbbox()
    assert 85 <= mark_box[2] - mark_box[0] <= 101 and mark_box[2] <= 400 - 12 + 1  # ~100 px wide, 12 px margin


def test_logo_with_half_opacity(tmp_path):
    from PIL import Image

    (tmp_path / "in").mkdir()
    make_test_image(tmp_path / "in" / "blue.png", (200, 100), color=(0, 0, 255))
    make_test_image(tmp_path / "logo.png", (40, 20), color=(255, 0, 0))
    run(tmp_path, kind="Logo image", logo=str(tmp_path / "logo.png"), position="Top left", size="50",
        opacity="50", margin="0")
    out = Image.open(tmp_path / "out" / "blue.png").convert("RGB")
    # logo 50% of 200 = 100×50 at (0, 0); red at 50% over blue = (128, 0, 127) give or take rounding
    r, g, b = out.getpixel((10, 10))
    assert abs(r - 128) <= 2 and g == 0 and abs(b - 127) <= 2
    assert out.getpixel((99, 49)) != (0, 0, 255) and out.getpixel((101, 51)) == (0, 0, 255)


def test_tiled_and_phone_photo(tmp_path):
    from PIL import Image

    (tmp_path / "in").mkdir()
    make_test_image(tmp_path / "in" / "phone.jpg", (300, 200), color=(0, 0, 0), exif_orientation=6)
    run(tmp_path, position="Tiled across the photo", size="20")
    out = Image.open(tmp_path / "out" / "phone.jpg").convert("L")
    assert out.size == (200, 300)  # turned upright first
    assert out.crop((0, 0, 100, 150)).getextrema()[1] > 200 and out.crop((100, 150, 200, 300)).getextrema()[1] > 200
    assert out.getexif().get(0x0110) == "TestCam"


def test_bad_inputs(tmp_path):
    (tmp_path / "in").mkdir()
    make_test_image(tmp_path / "in" / "a.jpg")
    (tmp_path / "in" / "broken.png").write_bytes(b"nope")
    (tmp_path / "bad_logo.png").write_bytes(b"nope")
    with pytest.raises(InputError, match="Type the watermark text"):
        run(tmp_path, text="   ")
    with pytest.raises(InputError, match="Choose the logo image"):
        run(tmp_path, kind="Logo image")
    with pytest.raises(InputError, match="logo could not be opened"):
        run(tmp_path, kind="Logo image", logo=str(tmp_path / "bad_logo.png"))
    with pytest.raises(InputError, match="Opacity"):
        run(tmp_path, opacity="0")
    with pytest.raises(InputError, match="Watermark width"):
        run(tmp_path, size="abc")
    r = run(tmp_path)
    assert r.items[0] == ("Photos watermarked", "1 of 2") and "Skipped" in r.rows[1][1]


def test_a_failed_save_skips_one_photo_not_the_batch(tmp_path, monkeypatch):
    # save_image reports a failed save (disk full, a file appeared meanwhile) with InputError, not ValueError
    from smallapps_win.spec import fail

    (tmp_path / "in").mkdir()
    make_test_image(tmp_path / "in" / "a.png")
    make_test_image(tmp_path / "in" / "b.png")
    real = app.save_image

    def flaky(img, path, *a, **k):
        if path.stem == "a":
            fail(f"Cannot write {path}: the disk is full. Free some space or choose another drive.")
        return real(img, path, *a, **k)

    monkeypatch.setattr(app, "save_image", flaky)
    r = run(tmp_path)
    assert r.items[0] == ("Photos watermarked", "1 of 2")
    assert r.rows[0][0] == "a.png" and "Skipped" in r.rows[0][1] and "disk is full" in r.rows[0][1]
    assert r.rows[1][1] == "b.png" and (tmp_path / "out" / "b.png").is_file()
