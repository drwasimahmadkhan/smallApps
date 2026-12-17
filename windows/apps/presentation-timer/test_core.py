from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def t(mono):
    return Tick.at(datetime(2026, 12, 17, 10, 0), mono=mono)


def test_even_plan_worked_by_hand():
    # 20 min slot - 5 min questions = 15 min of talk; 15 slides -> 1 min each
    r = core.plan("20", "15", "5", "5", "1")
    assert r.rows[0] == [1, "00:00", "01:00", "1 min"]
    assert r.rows[14] == [15, "14:00", "15:00", "1 min"]
    it = dict(r.items)
    assert it["Time per slide"] == "1 min"
    assert it["Talk time"] == "15 min of a 20 min slot"
    assert it["Questions"] == "from 15:00 for 5 min"
    assert it["First warning"] == "at 10:00 (5 min left)"
    assert it["Final warning"] == "at 14:00 (1 min left)"


def test_uneven_split_adds_up_exactly():
    # 600 s / 7 slides = 85.7 s: slides end at 86, 171, 257, 343, 429, 514 and 600 s
    assert core.slide_ends(600, 7) == [86, 171, 257, 343, 429, 514, 600]
    r = core.plan("10", "7", "0", "0", "0")
    assert [row[3] for row in r.rows] == ["1 min 26 s", "1 min 25 s", "1 min 26 s", "1 min 26 s",
                                          "1 min 26 s", "1 min 25 s", "1 min 26 s"]
    assert dict(r.items)["Time per slide"] == "1 min 26 s on average"
    assert dict(r.items)["Questions"] == "none planned"
    assert "very fast" in core.plan("5", "30", "0", "0", "0").note   # 10 s a slide


def test_bad_settings_are_refused():
    with pytest.raises(InputError, match="whole slot"):
        core.plan("10", "5", "10", "0", "0")
    with pytest.raises(InputError, match="final warning must come after"):
        core.plan("20", "10", "0", "2", "3")
    with pytest.raises(InputError, match="before the talk ends"):
        core.plan("10", "10", "5", "5", "1")
    with pytest.raises(InputError, match="whole number"):
        core.plan("10", "2.5", "0", "0", "0")
    with pytest.raises(InputError, match="at least 1"):
        core.plan("10", "0", "0", "0", "0")
    with pytest.raises(InputError, match="valid number"):
        core.plan("ten", "5", "0", "0", "0")


def test_live_timer_warnings_questions_and_overtime():
    # 3 min slot with 1 min questions -> 2 min talk; warnings at 1 min and 30 s left; slides end at 40, 80, 120 s
    view = app.SPEC["live"]({"slot": "3", "slides": "3", "qa": "1", "warn1": "1", "warn2": "0.5"})
    assert view.render(t(0)).sub == "Ready. Press Start when you begin."
    view.press("start", t(0))
    d = view.render(t(10))
    assert (d.big, d.tone, d.sub) == ("01:50", "normal", "On slide 1 of 3")
    d = view.render(t(70))
    assert (d.big, d.tone, d.chime) == ("00:50", "warn", True)
    assert d.lines[1] == "Slide 2 should finish by 01:20"
    assert view.render(t(75)).chime is False
    d = view.render(t(95))
    assert (d.tone, d.chime) == ("alert", True)
    d = view.render(t(120.5))
    assert (d.big, d.sub, d.tone, d.chime) == ("01:00", "Time for questions", "done", True)
    d = view.render(t(185))
    assert (d.big, d.sub, d.tone, d.chime) == ("+00:05", "Over the time slot", "alert", True)
    view.press("pause", t(185))
    view.press("reset", t(190))
    assert view.render(t(200)).big == "02:00"
