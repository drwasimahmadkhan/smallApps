from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = datetime(2026, 12, 17, 8, 0)   # Thursday 08:00
ALARMS = ("07:00 Weekdays Wake up\n09:00 Sat,Sun Weekend\n13:30 Mon-Fri Lunch\n16:45 Once Pick up\n"
          "06:00 20-12-2026 Flight\n06:00 2026-12-01 Old trip\n# 05:00 Daily ignored")


def tick(day, h, m, s=0, mono=0.0):
    return Tick.at(datetime(2026, 12, day, h, m, int(s), int(round((s % 1) * 1e6))), mono=mono)


def test_next_rings_worked_by_hand():
    r = core.schedule(ALARMS, NOW, "6", "10")
    assert [row[:3] for row in r.rows] == [
        ["Thu 17 Dec 2026", "13:30", "Lunch"], ["Thu 17 Dec 2026", "16:45", "Pick up"],
        ["Fri 18 Dec 2026", "07:00", "Wake up"], ["Fri 18 Dec 2026", "13:30", "Lunch"],
        ["Sat 19 Dec 2026", "09:00", "Weekend"], ["Sun 20 Dec 2026", "06:00", "Flight"]]
    assert [row[4] for row in r.rows][:3] == ["5 h 30 min", "8 h 45 min", "23 h"]
    assert r.rows[5][3] == "once on Sun 20 Dec 2026"
    it = dict(r.items)
    assert it["Next alarm"] == "Lunch at 13:30 on Thu 17 Dec 2026 (in 5 h 30 min)"
    assert it["Alarms"] == "6 (5 still to ring)"
    assert "Line 6 (Old trip, 01 Dec 2026) is in the past" in r.note


def test_repeat_words_and_day_ranges():
    a = core.parse_alarms("7:30 pm Daily Walk\n6:00 Monday,Wednesday Gym\n22:00 Fri-Mon Late shift\n8 am Pay bills")
    assert (a[0].hour, a[0].minute, a[0].repeats()) == (19, 30, "daily")
    assert a[1].days == frozenset({0, 2}) and a[1].label == "Gym"
    assert a[2].days == frozenset({4, 5, 6, 0}) and a[2].repeats() == "Mon, Fri, Sat, Sun"
    assert (a[3].hour, a[3].once, a[3].label) == (8, True, "Pay bills")


def test_bad_alarms_are_refused():
    with pytest.raises(InputError, match="start with the time"):
        core.parse_alarms("Wake up 07:00")
    with pytest.raises(InputError, match="hours 0-23"):
        core.parse_alarms("25:00 Daily")
    with pytest.raises(InputError, match="not a day of the week"):
        core.parse_alarms("07:00 Thursdayx Gym")
    with pytest.raises(InputError, match="not a real date"):
        core.parse_alarms("07:00 31-02-2026 Party")
    with pytest.raises(InputError, match="at least one alarm"):
        core.schedule("\n# only a comment", NOW, "5", "10")
    with pytest.raises(InputError, match="Snooze"):
        core.schedule(ALARMS, NOW, "5", "0")
    with pytest.raises(InputError, match="Rings to list"):
        app.compute({"alarms": ALARMS, "snooze": "10", "count": "many", "from": "2026-12-17 08:00"})


def test_live_rings_snoozes_and_stops():
    view = core.make_view({"alarms": "07:00 Daily Wake up\n07:00 Once Tea", "snooze": "5"})
    view.restore(None, from_form=True)          # opened from the form: its alarms are used
    d = view.render(tick(17, 6, 59, 58, mono=0))
    assert d.big == "06:59:58" and d.tone == "normal"
    d = view.render(tick(17, 7, 0, 0.5, mono=2.5))
    assert (d.big, d.tone, d.chime) == ("Wake up", "alert", True)
    assert d.sub == "07:00 alarm (+1 more) · snooze 5 min"
    assert view.render(tick(17, 7, 0, 1.5, mono=3.5)).chime is False   # chimes every 4 s
    assert view.render(tick(17, 7, 0, 5, mono=7)).chime is True
    assert view.press("snooze", tick(17, 7, 0, 10, mono=10)) == "Wake up: snoozed until 07:05."
    assert view.press("stop", tick(17, 7, 0, 12, mono=12)) == "Tea: stopped."
    d = view.render(tick(17, 7, 1, mono=60))
    assert d.tone == "normal" and any("Wake up" in l and "snoozed" in l for l in d.lines)
    d = view.render(tick(17, 7, 5, 11, mono=310))
    assert d.big == "Wake up" and d.chime is True
    d = view.render(tick(17, 7, 15, 11, mono=910))          # 10 minutes unanswered: stops by itself
    assert d.tone == "normal" and "Not answered: Thu 07:05 Wake up" in d.lines
    # the PC sleeps from 07:16 until 09:00 the next day: tomorrow's 07:00 is reported as missed, not rung
    view.render(tick(17, 7, 16, mono=920))
    d = view.render(tick(18, 9, 0, mono=921))
    assert d.tone == "normal" and any(l.startswith("Missed Fri 07:00 Wake up") for l in d.lines)


def test_saved_state_round_trip_and_first_start():
    view = core.make_view({"alarms": "06:30 Weekdays Office", "snooze": "10"})
    view.text_changed("06:45 Weekdays Office\n21:00 Daily Lights off", tick(17, 20, 0))
    assert "2 alarm(s) set" in view.press("apply", tick(17, 20, 0))
    saved = view.state()
    assert saved == {"alarms": "06:45 Weekdays Office\n21:00 Daily Lights off", "snooze": 10,
                     "applied": "2026-12-17T20:00:00"}
    again = core.make_view({"alarms": "07:00 Daily Example", "snooze": "10"})
    again.restore(saved, from_form=False)
    assert [a.label for a in again.alarms] == ["Office", "Lights off"]
    assert again.render(tick(17, 20, 30)).text.startswith("06:45")
    fresh = core.make_view({"alarms": "07:00 Daily Example", "snooze": "10"})
    fresh.restore(None, from_form=False)        # first start: the form's examples never ring unasked
    assert fresh.alarms == [] and "No alarms yet" in fresh.render(tick(17, 20, 30)).lines[-1]
    broken = core.make_view({"alarms": "", "snooze": "10"})
    broken.restore({"alarms": "nonsense line"}, from_form=False)
    assert broken.alarms == [] and "could not be used" in broken.render(tick(17, 20, 30)).lines[0]
