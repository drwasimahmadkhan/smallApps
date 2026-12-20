from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
NOW = datetime(2026, 12, 17, 22, 0)

REQUESTS = """DISPLAY:
[PROCESS] \\Device\\HarddiskVolume3\\Program Files\\Mozilla Firefox\\firefox.exe
Playing video

SYSTEM:
[DRIVER] Realtek High Definition Audio (HDAUDIO\\FUNC_01&VEN_10EC&DEV_0257)
An audio stream is currently in use.

AWAYMODE:
None.

EXECUTION:
Keine.

PERFBOOST:
None.

ACTIVELOCKSCREEN:
None.
"""


def test_flags_match_windows_constants():
    assert core.flags(False) == 0x80000001
    assert core.flags(True) == 0x80000003
    assert core.flags(True) == 2147483651


def test_minutes_and_until_a_time_including_after_midnight():
    p = core.plan({"mode": core.MINUTES, "minutes": "90"}, datetime(2026, 12, 17, 10, 0))
    assert p["end"] == datetime(2026, 12, 17, 11, 30)
    assert p["text"] == "PC stays awake (the screen may still turn off) until 11:30"
    p = core.plan({"mode": core.UNTIL, "until": "1:15 am", "keep_screen": True}, NOW)
    assert p["end"] == datetime(2026, 12, 18, 1, 15)
    assert p["text"] == "PC and screen stay on until 01:15 tomorrow"
    p = core.plan({"mode": core.UNTIL, "until": "22:00"}, NOW)       # exactly now -> this time tomorrow
    assert p["end"] == datetime(2026, 12, 18, 22, 0)
    assert core.plan({"mode": core.FOREVER}, NOW)["end"] is None


def test_clock_parsing():
    assert core.parse_clock("12:15 am") == (0, 15)
    assert core.parse_clock("12 pm") == (12, 0)
    assert core.parse_clock("5:30 p.m.") == (17, 30)
    assert core.parse_clock("0730") == (7, 30)


@pytest.mark.parametrize("v", [{"mode": core.MINUTES, "minutes": "0"}, {"mode": core.MINUTES, "minutes": "abc"},
                               {"mode": core.MINUTES, "minutes": "10081"}, {"mode": core.MINUTES, "minutes": "2.5"},
                               {"mode": core.UNTIL, "until": "25:00"}, {"mode": core.UNTIL, "until": "13 pm"},
                               {"mode": core.UNTIL, "until": "7:75"}, {"mode": core.UNTIL, "until": ""},
                               {"mode": "Forever and ever"}])
def test_bad_input_is_refused_with_a_message(v):
    with pytest.raises(InputError):
        core.plan(v, NOW)


def test_powercfg_requests_are_read_and_status_is_shown():
    req = core.parse_requests(REQUESTS)
    assert req["DISPLAY"] == ["[PROCESS] \\Device\\HarddiskVolume3\\Program Files\\Mozilla Firefox\\firefox.exe — Playing video"]
    assert len(req["SYSTEM"]) == 1 and req["EXECUTION"] == []        # "Keine." (German None.) is not a request
    assert core.requests_text({"SYSTEM": []}) == "No other program is keeping the PC awake."
    state = {"active": True, "end": datetime(2026, 12, 18, 1, 15), "started": datetime(2026, 12, 17, 20, 30),
             "text": "PC stays awake"}
    res = core.status(state, NOW, core.power_text(0, 64), core.requests_text(req))
    items = dict(res.items)
    assert items["Awake for"] == "1 h 30 min"
    assert items["Time left"] == "3 h 15 min"
    assert items["Power"] == "on battery, battery 64%"
    assert "On battery" in res.note
    assert core.power_text(1, 255) == "plugged in"
    assert core.duration(90061) == "1 d 1 h 1 min"
