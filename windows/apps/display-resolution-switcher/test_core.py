import ctypes
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

# what EnumDisplaySettingsW lists on a typical laptop panel: (width, height, bits, Hz), with old 8/16-bit repeats
RAW = [(1920, 1080, 32, 60), (1920, 1080, 32, 144), (1920, 1080, 16, 60), (1680, 1050, 32, 60),
       (1600, 900, 32, 60), (1366, 768, 32, 60), (1366, 768, 8, 60), (1280, 1024, 32, 60), (800, 600, 32, 60)]
CURRENT = (1920, 1080, 32, 144)
DISPLAYS = [{"device": "\\\\.\\DISPLAY1", "name": "Built-in Display", "primary": True},
            {"device": "\\\\.\\DISPLAY2", "name": "DELL P2419H", "primary": False}]


def test_windows_structures_have_the_documented_layout():
    # wingdi.h: sizeof(DEVMODEW) = 220, dmFields at 72, dmBitsPerPel at 168 (0xA8), dmPelsWidth at 172,
    # dmDisplayFrequency at 184; sizeof(DISPLAY_DEVICEW) = 4 + 64 + 256 + 4 + 256 + 256 = 840
    assert ctypes.sizeof(core.DEVMODEW) == 220
    assert core.DEVMODEW.dmFields.offset == 72
    assert (core.DEVMODEW.dmBitsPerPel.offset, core.DEVMODEW.dmPelsWidth.offset) == (168, 172)
    assert core.DEVMODEW.dmDisplayFrequency.offset == 184
    assert ctypes.sizeof(core.DISPLAY_DEVICEW) == 840
    dm = core.new_devmode()
    assert dm.dmSize == 220
    name = "\\\\.\\DISPLAY1"
    arr = core.WCHAR32(*name.encode("utf-16-le")[::2])
    assert core.wstr(arr) == name
    fr = "Écran intégré"                             # a French monitor name: UTF-16 units decoded, not bytes
    units = [int.from_bytes(fr.encode("utf-16-le")[i:i + 2], "little") for i in range(0, 2 * len(fr), 2)]
    assert core.wstr(core.WCHAR128(*units)) == fr


def test_reads_resolutions_like_people_type_them():
    assert core.parse_mode("1920x1080") == (1920, 1080, None)
    assert core.parse_mode(" 1920 × 1080 @ 144 ") == (1920, 1080, 144)
    assert core.parse_mode("1366X768 60Hz") == (1366, 768, 60)
    assert core.ratio(1920, 1080) == "16:9"
    assert core.ratio(1366, 768) == "≈16:9"          # 683:384 = 1.779, 0.06 % from 16:9
    assert core.ratio(1280, 1024) == "5:4"


def test_mode_list_is_deduplicated_biggest_first():
    m = core.modes(RAW)
    assert m[:3] == [(1920, 1080, 144), (1920, 1080, 60), (1680, 1050, 60)]
    assert len(m) == 7                               # 9 listed, minus the 16-bit and 8-bit repeats
    assert core.deepest_bits(RAW, 1366, 768, 60) == 32


def test_chooses_a_listed_mode_and_keeps_the_refresh_rate():
    m = core.modes(RAW)
    assert core.choose(m, 1920, 1080, None, CURRENT) == (1920, 1080, 144)     # keeps 144 Hz
    assert core.choose(m, 1366, 768, None, CURRENT) == (1366, 768, 60)        # 144 not offered: highest there
    assert core.choose(m, 1920, 1080, 60, CURRENT) == (1920, 1080, 60)
    assert core.pick_display(DISPLAYS, "") == DISPLAYS[0]
    assert core.pick_display(DISPLAYS, "2") == DISPLAYS[1]
    assert core.pick_display(DISPLAYS, "dell") == DISPLAYS[1]


def test_bad_input_is_refused_with_a_message():
    m = core.modes(RAW)
    with pytest.raises(InputError, match="not a resolution"):
        core.parse_mode("full hd")
    with pytest.raises(InputError, match="Width must be at least 320"):
        core.parse_mode("100x100")
    with pytest.raises(InputError, match="does not offer 2560x1440. Nearest it offers: 1920x1080"):
        core.choose(m, 2560, 1440, None, CURRENT)
    with pytest.raises(InputError, match="offered at 60 Hz, not 75 Hz"):
        core.choose(m, 1366, 768, 75, CURRENT)
    with pytest.raises(InputError, match="no display 3"):
        core.pick_display(DISPLAYS, "3")
    with pytest.raises(InputError, match="at least 5"):
        core.seconds("2")
    with pytest.raises(InputError, match="turned to portrait"):
        core.check_orientation(1)
    core.check_orientation(0)                       # landscape: allowed, no message


def test_list_and_messages():
    res = core.listing(DISPLAYS, DISPLAYS[0], core.modes(RAW), CURRENT)
    assert dict(res.items)["Now"] == "1920 x 1080 at 144 Hz"
    assert res.rows[0] == ["1920 x 1080", "16:9", "144 Hz", "in use"]
    assert core.change_message(-2) == "this display does not support that mode"
    assert core.change_message(7) == "Windows answered with code 7"
    text = core.describe(DISPLAYS[1], CURRENT, (1600, 900, 60), 15)
    assert text.startswith("Change DELL P2419H from 1920 x 1080 at 144 Hz to 1600 x 900 at 60 Hz?")
    assert "after 15 seconds" in text
