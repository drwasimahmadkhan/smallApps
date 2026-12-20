from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = datetime(2026, 12, 17, 10, 0)  # a Thursday


def test_time_left_worked_by_hand():
    # Thu 17 Dec 10:00 -> Fri 25 Dec 18:30 is 8 days 8 h 30 min = 200.5 hours.
    r = core.plan("Quaid Day", "2026-12-25 18:30", NOW, "Saturday and Sunday")
    it = dict(r.items)
    assert it["Time left"] == "8 days 8 h 30 min"
    assert it["Total hours"] == "200.5"
    assert it["Weeks"] == "1 week 1 day"
    assert it["Nights to go"] == "8"
    # days in between: Fri 18 ... Thu 24 = 7 days, minus Sat 19 and Sun 20 = 5
    assert it["Working days in between (saturday and sunday off)"] == "5"
    assert r.rows == [["7 days to go", "Fri 18 Dec 2026"], ["3 days to go", "Tue 22 Dec 2026"],
                      ["1 day to go", "Thu 24 Dec 2026"]]
    six = dict(core.plan("Quaid Day", "25-12-2026 6:30 pm", NOW, "Sunday only").items)
    assert six["Working days in between (sunday only off)"] == "6"


def test_working_days_over_long_and_short_spans():
    # 364 days in between = exactly 52 weeks -> 52 x 5 working days
    assert core.working_days_between(date(2026, 12, 17), date(2027, 12, 17), {5, 6}) == 260
    # Thu 1 Jan 2026 -> Mon 12 Jan: Fri 2, Mon 5 - Fri 9 = 6 (Sat/Sun 3, 4, 10, 11 off)
    assert core.working_days_between(date(2026, 1, 1), date(2026, 1, 12), {5, 6}) == 6
    assert core.working_days_between(date(2026, 1, 1), date(2026, 1, 12), set()) == 10
    assert core.working_days_between(date(2026, 1, 1), date(2026, 1, 2), {5, 6}) == 0
    assert core.working_days_between(date(2026, 1, 5), date(2026, 1, 1), {5, 6}) == 0


def test_passed_event_and_bad_input():
    r = core.plan("Meeting", "2026-12-17 08:00", NOW, "Saturday and Sunday")
    assert r.items[0] == ("Status", "Meeting was 2 h ago")
    assert r.rows == []
    with pytest.raises(InputError, match="what the event is"):
        core.plan("  ", "2026-12-25", NOW, "Saturday and Sunday")
    with pytest.raises(InputError, match="not a real date"):
        core.plan("Exam", "31-11-2026", NOW, "Saturday and Sunday")
    with pytest.raises(InputError, match="within 100 years"):
        core.plan("Exam", "2199-01-01", NOW, "Saturday and Sunday")
    with pytest.raises(InputError, match="weekend"):
        core.plan("Exam", "2027-01-01", NOW, "Mondays")
    with pytest.raises(InputError):
        app.compute({"name": "Exam", "when": "2027-01-01", "weekend": "Sunday only", "from": "yesterday"})


def test_app_counts_from_a_chosen_date():
    r = app.compute({"name": "Exams", "when": "2027-03-01", "weekend": "No weekend", "from": "2027-02-01"})
    it = dict(r.items)
    assert it["Time left"] == "28 days"           # February 2027 has 28 days
    assert it["Working days in between (no weekend off)"] == "27"


def test_live_countdown_rounds_up_and_chimes_once():
    view = core.make_view({"name": "Iftar", "when": "2026-12-17 18:00", "weekend": "Sunday only"}, now=NOW)
    assert view.render(Tick.at(datetime(2026, 12, 15, 15, 0))).big == "2d 03:00:00"
    d = view.render(Tick.at(datetime(2026, 12, 17, 17, 59, 59, 600000)))   # 0.4 s left still shows 1 s
    assert (d.big, d.tone, d.chime) == ("00:00:01", "warn", False)
    d = view.render(Tick.at(datetime(2026, 12, 17, 18, 0, 0, 200000)))
    assert (d.big, d.tone, d.chime) == ("It's time!", "done", True)
    d = view.render(Tick.at(datetime(2026, 12, 17, 18, 5)))
    assert d.chime is False and d.lines == ["Started 5 min ago"]
    late = core.make_view({"name": "Iftar", "when": "2026-12-17 18:00", "weekend": "Sunday only"}, now=NOW)
    assert late.render(Tick.at(datetime(2026, 12, 17, 19, 0))).chime is False  # opened after: no chime
    with pytest.raises(InputError):
        core.make_view({"name": "", "when": "2026-12-17 18:00"}, now=NOW)
