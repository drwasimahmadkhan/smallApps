from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
NOW = datetime(2026, 12, 17, 22, 15, 0)   # a Thursday evening


def V(**kw):
    v = {"action": core.SHUTDOWN, "when": core.AFTER, "delay": "60", "time": "", "message": "", "force": False}
    v.update(kw)
    return v


def test_delays_in_every_common_form():
    # 1 h 30 min = 5,400 s however it is written
    for text in ("90", "1:30", "90m", "1h 30m", "1 hour and 30 minutes", "1.5h"):
        assert core.delay_seconds(text) == 5400, text
    assert core.delay_seconds("0") == 0
    assert core.delay_seconds("45 sec") == 45
    assert core.span(5400) == "1 h 30 min" and core.span(45) == "45 s" and core.span(90061) == "1 day 1 h 1 min"


def test_shutdown_after_a_delay_builds_the_windows_command():
    p = core.plan(V(delay="1:30", message="Downloads done, shutting down"), NOW)
    assert p["seconds"] == 5400
    assert p["command"] == ["shutdown", "/s", "/t", "5400", "/c", "Downloads done, shutting down"]
    assert core.describe(p, NOW) == "Shut down this computer at 23:45 today (in 1 h 30 min)"
    r = core.plan(V(action=core.RESTART, delay="0", force=True), NOW)
    assert r["command"] == ["shutdown", "/r", "/t", "0", "/f"]
    assert core.plan(V(action=core.CANCEL), NOW)["command"] == ["shutdown", "/a"]


def test_clock_times_today_and_tomorrow():
    # 22:15 -> 23:30 is 1 h 15 min = 4,500 s; 06:00 has passed today, so tomorrow: 7 h 45 min = 27,900 s
    p = core.plan(V(when=core.AT, time="11:30 pm"), NOW)
    assert (p["seconds"], p["at"]) == (4500, datetime(2026, 12, 17, 23, 30))
    q = core.plan(V(when=core.AT, time="6 am", action=core.HIBERNATE), NOW)
    assert (q["seconds"], q["at"]) == (27900, datetime(2026, 12, 18, 6, 0))
    assert q["command"] is None            # the app times sleep/hibernate itself
    assert core.describe(q, NOW) == "Hibernate this computer at 06:00 tomorrow (in 7 h 45 min)"
    assert core.clock_time("12 am", NOW) == datetime(2026, 12, 18, 0, 0)      # midnight
    assert core.clock_time("12:05 pm", NOW) == datetime(2026, 12, 18, 12, 5)  # just past noon, tomorrow


def test_result_explains_how_to_cancel():
    p = core.plan(V(action=core.SLEEP, delay="30"), NOW)
    res = core.result(p, NOW, "started")
    assert dict(res.items)["Happens at"] == "Thu 17 Dec 2026, 22:45:00"
    assert res.rows[0][0] == "Keep this window open"


def test_bad_input_is_refused_with_a_message():
    with pytest.raises(InputError, match="not a length of time"):
        core.delay_seconds("soon")
    with pytest.raises(InputError, match="at most 7 days"):
        core.delay_seconds("200h")
    with pytest.raises(InputError, match="not a length of time"):
        core.delay_seconds("-5")
    with pytest.raises(InputError, match="not a time of day"):
        core.clock_time("25:00", NOW)
    with pytest.raises(InputError, match="1 to 12"):
        core.clock_time("13 pm", NOW)
    with pytest.raises(InputError, match="Type how long"):
        core.plan(V(delay=""), NOW)
    with pytest.raises(InputError, match="too long"):
        core.plan(V(message="x" * 600), NOW)
