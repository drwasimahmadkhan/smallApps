from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
NOW = datetime(2026, 12, 17, 14, 0, 0)


def test_idle_time_survives_the_49_day_tick_wrap():
    assert core.idle_seconds(70_000, 10_000) == 60.0
    # last input 5 s before the 32-bit counter wrapped, now 5 s after: 10 s idle, not -49.7 days
    assert core.idle_seconds(5_000, 2 ** 32 - 5_000) == 10.0


def test_watcher_warns_then_locks_once_per_time_away():
    w = core.Watcher(limit_s=300, warn_s=15)            # 5 minutes, beep at 4:45
    idle = [100, 285, 290, 300, 400, 3, 286, 301]
    got = [w.step(i) for i in idle]
    assert got == ["wait", "warn", "wait", "lock", "wait", "wait", "warn", "lock"]
    assert w.locks == 2
    assert w.seconds_left(400) == 0.0


def test_using_the_pc_cancels_a_warning():
    w = core.Watcher(limit_s=60, warn_s=10)
    assert [w.step(i) for i in (50, 4, 30, 50)] == ["warn", "wait", "wait", "warn"]
    assert w.seconds_left(30) == 30.0
    no_beep = core.Watcher(limit_s=60)
    assert [no_beep.step(i) for i in (59, 60)] == ["wait", "lock"]


def test_countdown_and_time_text():
    end = NOW + timedelta(seconds=60)
    assert core.countdown_step(NOW + timedelta(seconds=10), end, 15, False) == "wait"   # 50 s left
    assert core.countdown_step(NOW + timedelta(seconds=50), end, 15, False) == "warn"   # 10 s left
    assert core.countdown_step(NOW + timedelta(seconds=50), end, 15, True) == "wait"    # beeped already
    assert core.countdown_step(end, end, 15, True) == "lock"
    assert core.mmss(0.2) == "0:01" and core.mmss(3725) == "1:02:05"


def test_plans_and_questions():
    p = core.plan({"action": core.WATCH, "minutes": "10", "warn": ""})
    assert (p["idle"], p["warn"]) == (10, 0)
    assert core.describe(p, NOW).startswith("Lock this PC whenever nobody has used the mouse or keyboard for 10 minutes")
    c = core.plan({"action": core.COUNTDOWN, "countdown": "45", "warn": "30"})
    assert core.describe(c, NOW) == ("Lock this PC at 14:45 (45 min from now), even if someone is using it? "
                                     "A beep sounds 30 seconds before.")
    w = core.Watcher(600)
    w.step(120)
    st = core.status({"mode": core.WATCH, "idle": 10, "watcher": w, "started": NOW}, 120, NOW)
    assert dict(st.items)["Locks in"] == "8:00" and dict(st.items)["Locks after"] == "10 min without input"


def test_bad_input_is_refused_with_a_message():
    with pytest.raises(InputError, match="at least 1"):
        core.plan({"action": core.WATCH, "minutes": "0"})
    with pytest.raises(InputError, match="valid number"):
        core.plan({"action": core.WATCH, "minutes": "five"})
    with pytest.raises(InputError, match="warning must come before the lock"):
        core.plan({"action": core.WATCH, "minutes": "1", "warn": "60"})
    with pytest.raises(InputError, match="at most 1440"):
        core.plan({"action": core.COUNTDOWN, "countdown": "2000"})
    with pytest.raises(InputError, match="Choose what to do"):
        core.plan({"action": "Lock forever"})
