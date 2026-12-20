from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

S35 = "35×45 mm (Pakistan, UK, Schengen, India passport)"
US = "2×2 in / 51×51 mm (USA passport and visa, India visa)"


def run(tmp_path, **kw):
    v = {"files": "", "folder": str(tmp_path / "in"), "size": S35, "zoom": "100", "vpos": "30", "dpi": "300",
         "max_kb": "0", "out": str(tmp_path / "out")}
    v.update(kw)
    return app.compute(v)


def half_and_half(path, size=(1000, 1000)):
    from PIL import Image

    img = Image.new("RGB", size, (255, 0, 0))
    img.paste((0, 0, 255), (0, size[1] // 2, size[0], size[1]))  # top red, bottom blue
    img.save(path)
    return path


def test_pixel_sizes_by_hand():
    assert (core.px(35, 300), core.px(45, 300)) == (413, 531)  # 35/25.4×300 = 413.4, 45/25.4×300 = 531.5 -> 531
    assert (core.px(50.8, 300), core.px(50.8, 600)) == (600, 1200)  # 2 in at 300 and 600 DPI
    # 1000×1000 photo to 35:45: full height, width 1000×35/45 = 777.8 -> 778, centred at (1000-778)/2 = 111
    assert core.crop_box(1000, 1000, 35, 45, 100, 0) == (111, 0, 889, 1000)
    # zoom 200%: 389×500, centred across at 305; position 50 -> (1000-500)×0.5 = 250 from the top
    assert core.crop_box(1000, 1000, 35, 45, 200, 50) == (305, 250, 694, 750)
    assert core.crop_box(1000, 1000, 35, 45, 200, 100)[1] == 500


def test_zoom_and_position_choose_the_part(tmp_path):
    from PIL import Image

    (tmp_path / "in").mkdir()
    half_and_half(tmp_path / "in" / "me.jpg")
    r = run(tmp_path, zoom="200", vpos="0")
    out = Image.open(tmp_path / "out" / "me passport.jpg")
    assert out.size == (413, 531) and round(out.info["dpi"][0]) == 300
    assert out.convert("RGB").getpixel((200, 500))[0] > 200  # only the red top half was kept
    run(tmp_path, zoom="200", vpos="100", size=US, out=str(tmp_path / "us"))
    us = Image.open(tmp_path / "us" / "me passport.jpg").convert("RGB")
    assert us.size == (600, 600) and us.getpixel((300, 20))[2] > 200  # bottom (blue) half
    assert r.items[1] == ("Size", "35×45 mm = 413×531 px at 300 DPI")


def test_file_size_limit_and_small_photo(tmp_path):
    import numpy as np
    from PIL import Image

    (tmp_path / "in").mkdir()
    rng = np.random.default_rng(1)
    grainy = Image.fromarray(rng.integers(0, 255, (300, 300, 3), dtype=np.uint8)).resize((1500, 1500))
    grainy.save(tmp_path / "in" / "grainy.png")
    r = run(tmp_path, size=US, dpi="600", max_kb="300")
    data = (tmp_path / "out" / "grainy passport.jpg").stat().st_size
    assert data <= 300 * 1024 and 30 <= int(r.rows[0][3]) < 95  # quality lowered until it fits
    Image.fromarray(rng.integers(0, 255, (1500, 1500, 3), dtype=np.uint8)).save(tmp_path / "in" / "noise.png")
    r = run(tmp_path, size=US, dpi="600", max_kb="100", out=str(tmp_path / "o1"))
    assert "still over 100 KB" in next(row for row in r.rows if row[0] == "noise.png")[4]
    make_test_image(tmp_path / "in" / "tiny.jpg", (60, 80))
    r = run(tmp_path, out=str(tmp_path / "o2"))
    tiny = next(row for row in r.rows if row[0] == "tiny.jpg")
    assert "may look soft" in tiny[4]


def test_bad_inputs(tmp_path):
    (tmp_path / "in").mkdir()
    make_test_image(tmp_path / "in" / "a.jpg")
    (tmp_path / "in" / "bad.jpg").write_bytes(b"x")
    with pytest.raises(InputError, match="Zoom"):
        run(tmp_path, zoom="50")
    with pytest.raises(InputError, match="Up/down"):
        run(tmp_path, vpos="120")
    with pytest.raises(InputError, match="too small for a usable photo"):
        run(tmp_path, max_kb="5")
    with pytest.raises(InputError, match="photo size"):
        run(tmp_path, size="Huge")
    r = run(tmp_path)
    assert r.items[0] == ("Photos made", "1 of 2") and r.rows[1][1].startswith("Skipped")
