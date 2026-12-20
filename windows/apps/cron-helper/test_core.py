from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

START = datetime(2026, 12, 17, 9, 5)  # a Thursday


def form(**kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(start="2026-12-17 09:05", count="4")
    v.update(kw)
    return v


def times(c, start=START, n=4):
    return [t.strftime("%Y-%m-%d %H:%M") for t in c.next_runs(start, n)]


def test_office_hours_every_15_minutes():
    c = core.Cron("*/15 9-17 * * 1-5")
    assert core.explain(c) == "Every 15 minutes, between 09:00 and 17:59, on Monday to Friday."
    assert times(c) == ["2026-12-17 09:15", "2026-12-17 09:30", "2026-12-17 09:45", "2026-12-17 10:00"]
    # Friday 17:50: the last run that day was 17:45, so the next is Monday 21 Dec at 09:00.
    assert times(c, datetime(2026, 12, 18, 17, 50), 1) == ["2026-12-21 09:00"]


def test_both_day_fields_mean_either_day():
    c = core.Cron("0 9 1 * MON")
    # Mondays 21 and 28 Dec, then Friday 1 Jan 2027 (the 1st), then Monday 4 Jan.
    assert times(c) == ["2026-12-21 09:00", "2026-12-28 09:00", "2027-01-01 09:00", "2027-01-04 09:00"]
    r = app.compute(form(line="0 9 1 * MON"))
    assert "EITHER" in r.note
    # @weekly is Sunday midnight; 7 is Sunday too
    assert times(core.Cron("@weekly"), n=1) == ["2026-12-20 00:00"]
    assert times(core.Cron("0 12 * * 7"), n=1) == ["2026-12-20 12:00"]


def test_leap_day_and_a_day_that_never_comes():
    assert times(core.Cron("0 0 29 2 *"), n=2) == ["2028-02-29 00:00", "2032-02-29 00:00"]
    r = app.compute(form(line="0 0 30 2 *"))
    assert r.rows == []
    assert "never runs" in r.note


def test_build_lines_from_choices():
    r = app.compute(form(mode=app.BUILD, freq="Weekly", at_time="9:30 pm", weekdays="mon, wed-fri"))
    assert dict(r.items)["Cron line"] == "30 21 * * 1,3-5"
    assert r.rows[0][:3] == ["2026-12-17", "Thu", "21:30"]
    line, warn = core.build("Every N minutes", "7", "", "", "", "")
    assert line == "*/7 * * * *"
    assert "only 4 minutes apart" in warn  # :56 then :00
    assert core.build("Monthly", "", "08:00", "", "31", "")[0] == "0 8 31 * *"
    assert core.build("Yearly", "", "00:00", "", "14", "aug")[0] == "0 0 14 8 *"


def test_bad_lines_are_refused_with_a_reason():
    with pytest.raises(InputError, match="outside the minute range 0-59"):
        core.Cron("61 * * * *")
    with pytest.raises(InputError, match="step of 0"):
        core.Cron("*/0 * * * *")
    with pytest.raises(InputError, match="5 time fields"):
        core.Cron("0 0 * *")
    with pytest.raises(InputError, match="Quartz"):
        core.Cron("0 30 9 * * MON")
    with pytest.raises(InputError, match="goes backwards"):
        core.Cron("5-1 * * * *")
    with pytest.raises(InputError, match="not a valid value"):
        core.Cron("0 0 L * *")
    with pytest.raises(InputError, match="not a real time"):
        core.build("Daily", "", "25:00", "", "", "")
    with pytest.raises(InputError, match="How many next runs"):
        app.compute(form(count="1000"))
    with pytest.raises(InputError, match="February has no day 30"):
        core.build("Yearly", "", "00:00", "", "30", "Feb")
