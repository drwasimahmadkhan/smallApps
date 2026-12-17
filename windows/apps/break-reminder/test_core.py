from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

DAY = datetime(2026, 12, 17, 8, 0)


def t(mono):
    return Tick.at(datetime(2026, 12, 17, 10, 0), mono=mono)


def test_office_day_worked_by_hand():
    # 50 min work + 5 min breaks, every 4th break is 30 min: the cycle is 4 x 50 + 3 x 5 + 30 = 245 min
    r = core.day_plan("09:00", "17:00", "50", "5", "4", "30", DAY)
    assert r.rows[0] == [1, "09:00", "09:50", "Work", "50"]
    assert r.rows[1] == [2, "09:50", "09:55", "Short break", "5"]
    assert r.rows[7] == [8, "12:35", "13:05", "Long break", "30"]
    assert r.rows[-1] == [15, "15:50", "16:40", "Work", "50"]   # a 30 min break would run past 17:00
    it = dict(r.items)
    assert it["Work blocks"] == "8 (6 h 40 min of work)"
    assert it["Breaks"] == "6 short + 1 long = 1 h"
    assert it["Last work block ends"] == "16:40"


def test_short_last_block_and_night_shift():
    r = core.day_plan("9:00 am", "10:00 am", "45", "10", "0", "0", DAY)
    assert [row[1:] for row in r.rows] == [["09:00", "09:45", "Work", "45"], ["09:45", "09:55", "Short break", "10"],
                                           ["09:55", "10:00", "Work", "5"]]
    assert "shorter" in r.note
    night = core.day_plan("22:00", "02:00", "60", "10", "0", "0", DAY)
    assert dict(night.items)["Day"] == "22:00 to 02:00 (next day)"
    assert night.rows[-1][2] == "02:00"


def test_bad_settings_are_refused():
    with pytest.raises(InputError, match="Work minutes must be at least 5"):
        core.day_plan("09:00", "17:00", "3", "5", "0", "0", DAY)
    with pytest.raises(InputError, match="long break's minutes"):
        core.day_plan("09:00", "17:00", "50", "5", "4", "0", DAY)
    with pytest.raises(InputError, match="at least as long"):
        core.day_plan("09:00", "17:00", "50", "10", "2", "5", DAY)
    with pytest.raises(InputError, match="must differ"):
        core.day_plan("09:00", "9:00 am", "50", "5", "0", "0", DAY)
    with pytest.raises(InputError, match="valid number"):
        core.day_plan("09:00", "17:00", "fifty", "5", "0", "0", DAY)
    with pytest.raises(InputError):
        app.SPEC["live"]({"work": "50", "brk": "-5", "every": "0", "long_brk": "0"})


def test_live_cycle_chimes_tips_skip_and_pause():
    # 5 min work, 1 min break, long 2 min break after every 2nd work block: W300 S60 W300 L120
    view = core.make_view({"work": "5", "brk": "1", "every": "2", "long_brk": "2"})
    assert view.render(t(0)).big == "05:00"
    view.press("start", t(0))
    d = view.render(t(100))
    assert (d.big, d.tone, d.sub) == ("03:20", "normal", "Working")
    assert d.lines[-1] == "Next break at 10:03"
    assert view.render(t(250)).tone == "warn"
    d = view.render(t(301))
    assert (d.tone, d.chime, d.lines[0]) == ("done", True, core.TIPS[0])
    assert d.sub == "Short break: time to stand up and stretch"
    assert view.render(t(361)).chime is True and view.render(t(362)).chime is False
    d = view.render(t(661))
    assert d.sub.startswith("Long break") and d.lines[0] == core.TIPS[1] and d.big == "01:59"
    assert view.press("skip", t(700)) == "Skipped the break."
    d = view.render(t(700))
    assert (d.big, d.sub, d.chime, d.lines[0]) == ("05:00", "Working", False, "Breaks taken: 2")
    view.press("pause", t(700))
    assert view.render(t(900)).big == "05:00" and view.render(t(900)).sub == "Working (paused)"
