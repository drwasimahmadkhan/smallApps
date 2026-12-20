from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

# Get-CimInstance WmiMonitorBrightness on a laptop, through the app's ConvertTo-Json (one screen: a bare object)
ONE = ('\ufeff{"Name":"DISPLAY\\\\SDC4161\\\\4&2d7e6c5a&0&UID8388688_0","Current":40,"Active":true,'
       '"Levels":[0,10,20,30,40,50,60,70,80,90,100]}')
# two entries, one inactive (a docked laptop with the lid shut), formatted over several lines
TWO = """[
  {"Name": "DISPLAY\\\\BOE0A1C\\\\5&1&UID265988_0", "Current": 75, "Active": true, "Levels": [0, 25, 50, 75, 100]},
  {"Name": "DISPLAY\\\\LGD05E5\\\\4&9&UID8388688_0", "Current": 100, "Active": false, "Levels": []}
]"""


def test_reads_windows_answers():
    one = core.parse_wmi(ONE)
    assert one == [{"name": "DISPLAY\\SDC4161\\4&2d7e6c5a&0&UID8388688_0", "current": 40,
                    "levels": [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]}]
    assert core.friendly_name(one[0]["name"]) == "Built-in screen (SDC4161)"
    two = core.parse_wmi(TWO)
    assert len(two) == 1 and two[0]["current"] == 75      # the inactive screen is left out
    assert core.parse_wmi("") == []                        # a desktop PC: the WMI class is missing


def test_new_level_and_supported_steps():
    assert core.new_level(40, core.UP, 10) == 50
    assert core.new_level(95, core.UP, 10) == 100          # never past 100
    assert core.new_level(12, core.DOWN, 10) == 5          # dimmer stops at 5 % ...
    assert core.new_level(3, core.DOWN, 10) == 3           # ... and never brightens a screen already lower
    levels = [0, 25, 50, 75, 100]
    assert core.snap(60, levels) == 50                     # 10 from 50, 15 from 75
    assert core.snap(62, levels) == 50                     # 12 from 50, 13 from 75
    assert core.snap(37, [0, 25, 50]) == 25                # 12 from 25, 13 from 50
    assert core.snap(45, [40, 50]) == 50                   # a tie goes to the brighter level
    assert core.snap(33, []) == 33                         # no list: any level


def test_monitor_ranges_by_hand():
    # a monitor that reports 10..60: 35 is half way -> 50 %, and 50 % back gives 35
    assert core.to_percent(35, 10, 60) == 50
    assert core.from_percent(50, 10, 60) == 35
    # 0..255 range: 33 % of 255 = 84.15 -> 84
    assert core.from_percent(33, 0, 255) == 84
    assert core.to_percent(84, 0, 255) == 33               # 84/255 = 32.9 % -> 33
    assert core.to_percent(5, 5, 5) == 100                 # a broken range never divides by zero


def test_inputs_and_confirmation_text():
    assert core.wanted({"action": core.SET, "preset": "Indoors 50%", "level": "abc"}) == (core.SET, 50)
    assert core.wanted({"action": core.SET, "preset": "(type a level)", "level": " 35 "}) == (core.SET, 35)
    assert core.wanted({"action": core.DOWN, "step": "15"}) == (core.DOWN, 15)
    assert core.describe(core.SET, 5, core.ALL).startswith("Set the brightness of all screens to 5%? Below 10%")
    assert core.describe(core.UP, 10, core.EXTERNAL) == "Make the external monitors 10% brighter?"
    assert "Brightness = [byte]40}" in core.set_script(40)


def test_bad_input_is_refused_with_a_message():
    with pytest.raises(InputError, match="at most 100"):
        core.wanted({"action": core.SET, "level": "120"})
    with pytest.raises(InputError, match="at least 0"):
        core.wanted({"action": core.SET, "level": "-5"})
    with pytest.raises(InputError, match="valid number"):
        core.wanted({"action": core.SET, "level": "bright"})
    with pytest.raises(InputError, match="at least 1"):
        core.wanted({"action": core.UP, "step": "0"})
    with pytest.raises(InputError, match="which screens"):
        core.wanted({"action": core.SHOW, "which": "TV"})
    with pytest.raises(InputError, match="DDC/CI"):
        core.table([], core.SHOW)
    with pytest.raises(InputError, match="could not read"):
        core.parse_wmi("{not json")
    with pytest.raises(ValueError):
        core.set_script(101)


def test_result_table():
    rows = [{"name": "Built-in screen (SDC4161)", "kind": "Windows (WMI)", "before": 40, "after": 50, "status": "changed"},
            {"name": "DELL P2419H", "kind": "DDC/CI", "before": 70, "after": None,
             "status": "the monitor refused (switch on DDC/CI in its menu)"}]
    res = core.table(rows, core.UP)
    d = dict(res.items)
    assert d["Brightness now"] == "50%" and d["Changed"] == "1 of 2"
    assert res.rows[1] == ["DELL P2419H", "DDC/CI", "70%", "", "the monitor refused (switch on DDC/CI in its menu)"]
