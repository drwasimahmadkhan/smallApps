from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
WHEN = datetime(2026, 12, 17, 10, 30, 0)


def test_colour_codes_worked_by_hand():
    # orange #FF8000: max 1, min 0 -> lightness 50 %, saturation 100 %, hue (128/255)*60 = 30.1 -> 30
    d = dict(core.describe((255, 128, 0)))
    assert d["HEX"] == "#FF8000"
    assert d["HSL"] == "hsl(30, 100%, 50%)"
    assert d["HSV"] == "hsv(30, 100%, 100%)"
    assert d["CMYK"] == "0%, 50%, 100%, 0%"   # K = 0, M = 1 - 128/255 = 0.498 -> 50 %
    # mid grey 128: lightness 128/255 = 50.2 % -> 50; K = 1 - 0.502 = 0.498 -> 50 %
    assert core.hsl((128, 128, 128)) == (0, 0, 50)
    assert core.cmyk((128, 128, 128)) == (0, 0, 0, 50)
    assert core.cmyk((0, 0, 0)) == (0, 0, 0, 100)


def test_nearest_css_colour_names():
    assert len(core.CSS_COLORS) == 148          # CSS Color Module Level 4 lists 148 names
    assert core.nearest_name((250, 128, 114))[0] == "salmon"      # #FA8072 exactly
    assert core.nearest_name((70, 130, 180)) == ("steelblue", 0.0)
    name, diff = core.nearest_name((254, 2, 1))
    assert name == "red" and 0 < diff < 2
    assert dict(core.describe((255, 0, 0)))["Named colour"] == "red"


def test_sampling_a_patch_and_averaging():
    img = Image.new("RGB", (7, 7), (0, 0, 255))
    img.putpixel((3, 3), (255, 0, 0))
    one = core.sample(img, (100, 200), (103, 203), 1)
    assert one["rgb"] == (255, 0, 0) and one["count"] == 1
    # 3 x 3: one red + eight blue -> R 255/9 = 28.3 -> 28, B 8*255/9 = 226.7 -> 227
    three = core.sample(img, (100, 200), (103, 203), 3)
    assert three["rgb"] == (28, 0, 227) and three["count"] == 9
    assert three["grid"][2][2] == "#FF0000" and three["grid"][0][0] == "#0000FF"
    res = core.result(three, (103, 203), 3)
    assert dict(res.items)["Position"] == "x 103, y 203" and len(res.rows) == 5


def test_screen_corner_patch_is_kept_on_screen():
    # pointer at the very top-left of a 1920 x 1080 screen, 9 x 9 average: half-width 4 -> pixels 0..4
    box = core.patch_box((0, 0), 9, (0, 0, 1920, 1080))
    assert box == (0, 0, 5, 5)
    s = core.sample(Image.new("RGB", (5, 5), (10, 20, 30)), box[:2], (0, 0), 9)
    assert s["count"] == 25 and s["rgb"] == (10, 20, 30)
    assert s["grid"][0][0] == "—"      # two pixels up-left of the corner is off the screen


def test_bad_input_is_refused():
    with pytest.raises(InputError, match="x, y"):
        core.position("640")
    with pytest.raises(InputError, match="valid number"):
        core.position("640, abc")
    with pytest.raises(InputError, match="off the screen"):
        core.patch_box((2000, 10), 1, (0, 0, 1920, 1080))
    with pytest.raises(InputError, match="how many pixels"):
        core.area("100 × 100")
    with pytest.raises(InputError, match="not a .csv"):
        core.log_path("colours.xlsx")


def test_colour_log_appends_reads_back_and_guards_cells(tmp_path):
    log = core.log_path(str(tmp_path / "colours.csv"))
    assert core.add_to_log(log, (255, 128, 0), (10, 20), "logo orange", WHEN) == 1
    assert core.add_to_log(log, (0, 0, 0), (-5, 7), "=HYPERLINK(1)", WHEN) == 2
    raw = log.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbfTime,Name,HEX")
    assert b"'=HYPERLINK(1)" in raw         # a formula-like name cannot run in Excel
    h = core.history(log)
    assert dict(h.items)["Saved colours"] == "2" and h.rows[0][2] == "#000000"   # newest first
    other = tmp_path / "other.csv"
    other.write_text("Date,Amount\n1,2\n", encoding="utf-8")
    with pytest.raises(InputError, match="not a colour log"):
        core.add_to_log(other, (1, 2, 3), (0, 0), "", WHEN)
    assert other.read_text(encoding="utf-8") == "Date,Amount\n1,2\n"   # left untouched
