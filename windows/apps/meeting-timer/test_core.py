from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

DAY = datetime(2026, 12, 17, 9, 0)
AGENDA = "Welcome | 5\nLast week's numbers | 10\nNew orders | 15\nQuestions | 10\nNext steps | 5"


def t(mono):
    return Tick.at(datetime(2026, 12, 17, 10, 0), mono=mono)


def test_plan_and_cost_worked_by_hand():
    # 45 minutes from 10:30; 6 people at Rs 1,000 an hour = Rs 6,000 an hour = Rs 100 a minute -> Rs 4,500
    r = core.plan(AGENDA, "10:30", "6", "1,000", core.PER_HOUR, DAY)
    it = dict(r.items)
    assert it["Meeting length"] == "45 min"
    assert it["Ends at"] == "11:15"
    assert it["Cost of the meeting"] == "Rs 4,500"
    assert it["Cost per minute"] == "Rs 100"
    assert r.rows[0] == [1, "Welcome", "5", "10:30", "10:35", "Rs 500"]
    assert r.rows[2] == [3, "New orders", "15", "10:45", "11:00", "Rs 1,500"]
    assert r.rows[4] == [5, "Next steps", "5", "11:10", "11:15", "Rs 500"]
    # Rs 176,000 a month over 176 working hours is the same Rs 1,000 an hour
    monthly = dict(core.plan(AGENDA, "10:30 am", "6", "176000", core.PER_MONTH, DAY).items)
    assert monthly["Cost of the meeting"] == "Rs 4,500"


def test_agenda_lines_in_several_forms_and_midnight():
    items = core.parse_agenda("Sales update - 10 min\nQ&A 7.5\n\nIntro | 2.5m\nTop 3 risks: 4")
    assert items == [("Sales update", 600), ("Q&A", 450), ("Intro", 150), ("Top 3 risks", 240)]
    r = core.plan("Planning | 45", "11:30 pm", "2", "0", core.PER_HOUR, DAY)
    assert dict(r.items)["Ends at"] == "00:15 (next day)"
    assert dict(r.items)["Cost of the meeting"] == "Rs 0"
    assert r.rows[0][2] == "45"


def test_bad_input_is_refused():
    with pytest.raises(InputError, match="needs a name and minutes"):
        core.parse_agenda("Welcome")
    with pytest.raises(InputError, match="at least 0.5"):
        core.parse_agenda("Welcome | 0")
    with pytest.raises(InputError, match="longer than 12 hours"):
        core.parse_agenda("\n".join(f"Part {i} | 240" for i in range(4)))
    with pytest.raises(InputError, match="Type the agenda"):
        core.parse_agenda("  \n ")
    with pytest.raises(InputError, match="People attending"):
        core.plan(AGENDA, "10:30", "0", "1000", core.PER_HOUR, DAY)
    with pytest.raises(InputError, match="valid number"):
        core.plan(AGENDA, "10:30", "6", "1e3", core.PER_HOUR, DAY)
    with pytest.raises(InputError, match="Start time"):
        core.plan(AGENDA, "25:00", "6", "1000", core.PER_HOUR, DAY)


def test_live_run_warns_rings_and_totals():
    # two people at Rs 1,800 an hour each = Rs 1 a second together
    run = core.MeetingRun([("A", 120), ("B", 60)], 2, 1800)
    assert run.render(t(0)).sub == "Ready: A (02:00). Press Start."
    run.press("start", t(0))
    assert (run.render(t(80)).big, run.render(t(80)).tone) == ("00:40", "normal")
    assert run.render(t(95)).tone == "warn"            # 25 s left, warning at a quarter of 2 min = 30 s
    d = run.render(t(121))
    assert (d.big, d.tone, d.chime) == ("+00:01", "alert", True)
    assert run.render(t(125)).chime is False
    run.press("next", t(130))
    d = run.render(t(130))
    assert d.big == "01:00" and "cost so far Rs 130" in d.lines[0]
    assert d.lines[1].startswith("done") and "took 02:10" in d.lines[1]
    run.press("pause", t(150))
    assert run.render(t(500)).big == "00:40" and run.render(t(500)).sub.endswith("(paused)")
    run.press("start", t(500))
    assert run.press("next", t(520)) == "Meeting finished."
    d = run.render(t(900))
    assert (d.big, d.tone) == ("Done", "done")
    assert d.sub == "Took 02:50 (-00:10 vs. plan) · cost Rs 170"


def test_app_view_from_form_values():
    view = app.SPEC["live"]({"agenda": "Stand-up | 15", "people": "8", "rate": "500", "kind": core.PER_HOUR})
    assert view.items == [("Stand-up", 900)] and view.people == 8 and view.hourly == 500
    with pytest.raises(InputError):
        app.SPEC["live"]({"agenda": "Stand-up | 15", "people": "eight", "rate": "500", "kind": core.PER_HOUR})
