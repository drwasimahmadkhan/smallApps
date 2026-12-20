from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

FRI_1PM = datetime(2026, 12, 18, 13, 0)    # 18 December 2026 is a Friday


def tick(sec):
    return Tick.at(FRI_1PM + timedelta(seconds=sec), mono=sec)


TEXT = ("in 20 min Take the roti off\nat 2:30 pm Call the bank\nevery 2 h from 09:00 to 17:00 Water\n"
        "daily 21:00 Plan tomorrow\n20-12-2026 10:00 Pay bill\n16-12-2026 10:00 Old one")


def test_schedule_for_the_next_day_worked_by_hand():
    r = core.schedule(TEXT, FRI_1PM, "24", "5")
    assert [(row[0][:3], row[1], row[2]) for row in r.rows] == [
        ("Fri", "13:00", "Water"), ("Fri", "13:20", "Take the roti off"), ("Fri", "14:30", "Call the bank"), ("Fri", "15:00", "Water"),
        ("Fri", "17:00", "Water"), ("Fri", "21:00", "Plan tomorrow"), ("Sat", "09:00", "Water"),
        ("Sat", "11:00", "Water")]                # 13:00 on Saturday is 24 h on: the end is not included
    assert r.rows[0][3:] == ["every 2 h, 09:00 to 17:00 daily", "now"]
    assert r.rows[1] == ["Fri 18 Dec 2026", "13:20", "Take the roti off", "once", "in 20 min"]
    assert r.rows[-1][4] == "in 22 h"
    it = dict(r.items)
    assert it["Reminders"] == "6 (5 still to pop up)"
    assert it["Pop-ups in the next 1 d"] == "8"
    assert "Line 6 (Old one, 16 Dec 2026 10:00) is in the past." in r.note


def test_lengths_of_time():
    for text, secs in (("1h30m", 5400), ("1 h 30 min", 5400), ("1:30", 5400), ("45", 2700), ("2 hours", 7200),
                       ("1.5 h", 5400), ("3 days", 259200)):
        assert core.parse_span(text, "x") == secs
    (r,) = core.parse_reminders("in 1h30m Call Ali")
    assert (r.delay, r.message) == (5400, "Call Ali")


def test_pop_up_chimes_snoozes_and_reports_missed():
    view = core.make_view({"reminders": "in 20 min Tea\nevery 45 min Water", "snooze": "5"})
    d = view.render(tick(0))
    assert (d.big, d.sub) == ("13:00", "Next: Tea at 13:20")
    assert d.lines == ["Fri 13:20  Tea  (in 20 min)", "Fri 13:45  Water  (in 45 min)",
                       "Fri 14:30  Water  (in 1 h 30 min)", "Fri 15:15  Water  (in 2 h 15 min)"]
    d = view.render(tick(1200))
    assert (d.big, d.tone, d.chime, d.disabled) == ("Tea", "alert", True, {"apply"})
    assert [view.render(tick(s)).chime for s in (1201, 1215, 1230, 1260)] == [False, True, True, False]
    assert view.press("snooze", tick(1260)) == "Tea: again at 13:26."
    assert "Fri 13:26  Tea  (in 5 min)" in view.render(tick(1261)).lines
    assert view.render(tick(1560)).big == "Tea"
    assert view.press("done", tick(1570)) == "Tea: done."
    d = view.render(tick(1560 + 3 * 3600))                      # 16:26 after the PC slept
    assert d.big == "Water" and d.sub.endswith("16:00")        # 26 min late: still shown
    assert d.lines[0].startswith("Missed: Water x3 (last due Fri 18 Dec 15:15")


def test_saved_reminders_come_back_and_first_start_is_empty():
    view = core.make_view({"reminders": "every 45 min Water", "snooze": "10"})
    view.render(tick(0))
    saved = view.state()
    again = core.make_view({"reminders": "", "snooze": "5"})
    again.restore(saved, from_form=False)
    assert (again.text, again.snooze, again.applied) == ("every 45 min Water", 10, FRI_1PM)
    fresh = core.make_view({"reminders": TEXT, "snooze": "5"})
    fresh.restore(None, from_form=False)
    assert fresh.reminders == [] and "No reminders yet" in fresh.render(tick(0)).lines[-1]


def test_bad_reminders_are_refused():
    for bad, msg in (("tomorrow call Ali", "start with when"), ("in 0 min Tea", "1 minute to 30 days"),
                     ("every 2 h from 17:00 to 09:00 Walk", "later in the same day"),
                     ("at 25:00 Tea", "not a time of day"), ("every 30 sec Water", "minutes, hours or days"),
                     ("in 20 fortnights Tea", "minutes, hours or days"),
                     ("in 2 weeks Tea", "minutes, hours or days"), ("in 20 Tea", "minutes, hours or days"), ("31-02-2027 10:00 Bill", "not a real date")):
        with pytest.raises(InputError, match=msg):
            core.parse_reminders(bad)
    with pytest.raises(InputError, match="at least 1"):
        app.SPEC["live"]({"reminders": "in 5 min Tea", "snooze": "0"})
    with pytest.raises(InputError, match="at least one reminder"):
        core.schedule("# only a comment", FRI_1PM, "24", "5")
