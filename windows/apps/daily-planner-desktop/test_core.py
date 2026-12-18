from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

DAY = ("13:00-14:00 Lunch and Zuhr\n16:00-16:30 Team call\nWrite the sales report 2h\nEmails 30m\n"
       "! Call the supplier 15m\nGym 1h30m\nx Bank visit 45m\nRead {read}")


def values(read="4h", split=True, gap="5"):
    return {"plan": DAY.format(read=read), "start": "09:00", "end": "18:00", "gap": gap, "split": split}


def test_day_plan_worked_by_hand():
    # free: 09:00-13:00, 14:00-16:00, 16:30-18:00; urgent first, then typed order, each in the first gap it fits
    r = core.plan_result(values())
    assert r.rows == [["09:00", "09:15", "Call the supplier", "Task", 15], ["09:15", "09:20", "Free", "Free", 5],
                      ["09:20", "11:20", "Write the sales report", "Task", 120], ["11:20", "11:25", "Free", "Free", 5],
                      ["11:25", "11:55", "Emails", "Task", 30], ["11:55", "13:00", "Free", "Free", 65],
                      ["13:00", "14:00", "Lunch and Zuhr", "Fixed", 60], ["14:00", "15:30", "Gym", "Task", 90],
                      ["15:30", "16:00", "Free", "Free", 30], ["16:00", "16:30", "Team call", "Fixed", 30],
                      ["16:30", "18:00", "Free", "Free", 90]]
    it = dict(r.items)
    assert it["Tasks planned"] == "4 of 5 (4 h 15 min)"
    assert it["Fixed blocks"] == "2 (1 h 30 min)"
    assert it["Free time left"] == "3 h 15 min"          # 540 - 255 - 90 = 195 min
    assert it["Did not fit"] == "Read (4 h)"
    assert "4 h of tasks did not fit" in r.note and "1 task(s) marked x" in r.note


def test_a_long_task_is_split_only_when_allowed():
    # a 2 h read fits in no single gap; the gaps left are 12:00-13:00, 15:35-16:00 and 16:30-18:00
    rows = core.plan_result(values(read="2h")).rows
    assert [r[:3] for r in rows if r[2].startswith("Read")] == [
        ["12:00", "13:00", "Read (part 1 of 3)"], ["15:35", "16:00", "Read (part 2 of 3)"],
        ["16:30", "17:05", "Read (part 3 of 3)"]]
    assert dict(core.plan_result(values(read="2h", split=False)).items)["Did not fit"] == "Read (2 h)"
    assert core.duration("1:30", "x") == core.duration("1.5 h", "x") == core.duration("90 min", "x") == 90


def test_live_window_follows_the_day_and_replans():
    view = core.make_view({"plan": "10:00-10:30 Call\nReport 1h\nEmails 20m", "start": "09:00", "end": "12:00",
                           "gap": "0", "split": True})
    d = view.render(Tick.at(datetime(2026, 12, 18, 9, 58, 30), mono=0))
    assert (d.big, d.sub, d.tone, d.chime) == ("01:30", "Now: Report until 10:00", "warn", False)
    assert d.lines == ["10:00-10:30  Call", "10:30-10:50  Emails"]
    d = view.render(Tick.at(datetime(2026, 12, 18, 10, 0), mono=90))
    assert (d.big, d.sub, d.chime) == ("30:00", "Fixed: Call until 10:30", True)
    view.text_changed("10:00-10:30 Call\nx Report 1h\nEmails 20m\nTea 15m", Tick.at(datetime(2026, 12, 18, 10, 40), mono=600))
    assert view.press("replan", Tick.at(datetime(2026, 12, 18, 10, 40, 20), mono=620)) == "Planned from 10:40."
    d = view.render(Tick.at(datetime(2026, 12, 18, 10, 40, 30), mono=630))
    assert (d.big, d.sub) == ("19:30", "Now: Emails until 11:00")
    assert d.lines == ["11:00-11:15  Tea"]
    assert view.render(Tick.at(datetime(2026, 12, 18, 12, 5), mono=700)).sub == "The planned day is over"


def test_bad_days_are_refused():
    base = {"start": "09:00", "end": "18:00", "gap": "5", "split": True}
    for plan, msg in (("Write report", "needs a time range"), ("14:00-13:00 Lunch", "end time must be after"),
                      ("10:00-11:00 A\n10:30-11:30 B", "overlap"), ("07:00-08:00 Gym", "outside the day"),
                      ("Tea 2m", "5 minutes to 12 hours"), ("", "Type your day")):
        with pytest.raises(InputError, match=msg):
            core.plan_result({**base, "plan": plan})
    with pytest.raises(InputError, match="must be after its start"):
        core.plan_result({**base, "plan": "Report 1h", "end": "08:00"})
    with pytest.raises(InputError, match="valid number"):
        app.SPEC["live"]({**base, "plan": "Report 1h", "gap": "five"})
