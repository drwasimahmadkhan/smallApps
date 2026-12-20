from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
WHEN = datetime(2026, 12, 17, 22, 5, 9)
# main screen 1920x1080 at (0,0); a second 1280x1024 screen to its LEFT, so the desktop starts at x = -1280
SCREENS = {"main": (0, 0, 1920, 1080), "all": (-1280, 0, 3200, 1080)}


def test_region_forms_and_clipping_to_the_screens():
    assert core.parse_region("100, 200, 800, 600") == (100, 200, 800, 600)
    assert core.parse_region("800x600-1280+16") == (-1280, 16, 800, 600)
    # 1900..2099 wide region: only 1900..1919 is on screen -> 20 pixels wide; 1000..1199 tall -> 80 on screen
    assert core.clip((1900, 1000, 200, 200), SCREENS["all"]) == (1900, 1000, 20, 80)
    # Pillow's bbox uses right/bottom just outside the area: 100+800 = 900, 200+600 = 800
    assert core.bbox((100, 200, 800, 600)) == (100, 200, 900, 800)


def test_two_mouse_points_in_any_order():
    # corners (500, 400) and (100, 100): left 100, top 100, width 500-100+1 = 401, height 400-100+1 = 301
    assert core.box_from_points((500, 400), (100, 100)) == (100, 100, 401, 301)
    p = core.plan({"mode": core.POINTS, "folder": str(Path(__file__).parent), "delay": "0"})
    assert p["delay"] == 3  # 0 s would give no time to move the mouse between corners
    assert core.target(p, SCREENS, points=((-10, 5), (20, 40))) == (-10, 5, 31, 36)


def test_bad_input_is_refused_with_a_message(tmp_path):
    with pytest.raises(InputError, match="four numbers"):
        core.parse_region("100, 200, 800")
    with pytest.raises(InputError, match="at least 1 pixel"):
        core.parse_region("0, 0, 0, 600")
    with pytest.raises(InputError, match="off the screen"):
        core.clip((5000, 0, 100, 100), SCREENS["all"])
    with pytest.raises(InputError, match="almost the same"):
        core.box_from_points((10, 10), (11, 12))
    with pytest.raises(InputError, match="does not allow"):
        core.clean_prefix("shot:1")
    with pytest.raises(InputError, match="keeps for itself"):
        core.clean_prefix("CON")
    with pytest.raises(InputError, match="at most 60"):
        core.plan({"mode": core.MAIN, "folder": str(tmp_path), "delay": "90"})
    with pytest.raises(InputError, match="Folder not found"):
        core.plan({"mode": core.MAIN, "folder": str(tmp_path / "missing"), "delay": "1"})


def test_saves_with_date_and_time_and_never_replaces(tmp_path):
    p = core.plan({"mode": core.MAIN, "folder": str(tmp_path), "delay": "", "prefix": "  Bug  report ",
                   "format": "PNG (sharp, bigger file)"})
    img = Image.new("RGB", (40, 30), (10, 120, 200))
    first, res = core.save(img, p, (0, 0, 40, 30), WHEN)
    second, _ = core.save(img, p, (0, 0, 40, 30), WHEN)
    assert first.name == "Bug report 2026-12-17 22-05-09.png"
    assert second.name == "Bug report 2026-12-17 22-05-09 (2).png"
    assert dict(res.items)["Size"] == "40 × 30 pixels"
    with Image.open(first) as back:
        assert back.size == (40, 30) and back.getpixel((5, 5)) == (10, 120, 200)


def test_jpg_and_clipboard_bitmap(tmp_path):
    p = core.plan({"mode": core.REGION, "region": "0,0,10,10", "folder": str(tmp_path), "delay": "0",
                   "format": "JPG (photo-like, smaller)"})
    path, _ = core.save(Image.new("RGB", (10, 10), "white"), p, (0, 0, 10, 10), WHEN)
    assert path.suffix == ".jpg"
    dib = core.dib_bytes(Image.new("RGB", (3, 2), (255, 0, 0)))
    # BITMAPINFOHEADER is 40 bytes; rows are padded to 4 bytes: 3 px * 3 bytes = 9 -> 12 bytes, 2 rows = 24
    assert int.from_bytes(dib[:4], "little") == 40 and len(dib) == 40 + 24
    assert dib[40:43] == bytes([0, 0, 255])  # BMP stores blue, green, red
