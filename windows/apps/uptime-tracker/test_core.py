from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
PKT = timezone(timedelta(hours=5))
NS = 'xmlns="http://schemas.microsoft.com/win/2004/08/events/event"'


def ev(provider, eid, utc, data=""):
    return (f"<Event {NS}><System><Provider Name='{provider}' Guid='{{x}}'/><EventID Qualifiers='0'>{eid}</EventID>"
            f"<TimeCreated SystemTime='{utc}'/><Computer>DESKTOP-PK</Computer></System>"
            f"<EventData>{data}</EventData></Event>")


KG, KP, PT = "Microsoft-Windows-Kernel-General", "Microsoft-Windows-Kernel-Power", "Microsoft-Windows-Power-Troubleshooter"
# Times in UTC; Pakistan is UTC+5. Day 1 (16 Dec PKT): on 09:00-13:00, asleep, woke 14:00, shut down 23:30 PKT.
# Day 2 (17 Dec PKT): started 08:00 PKT, still on at 12:00 PKT ("now").
LOG = "<Events>" + "".join([
    ev(KG, 12, "2026-12-16T04:00:00.0000000Z"),
    ev(KP, 42, "2026-12-16T08:00:00.5000000Z"),
    ev(PT, 1, "2026-12-16T09:00:05.0000000Z",
       "<Data Name='SleepTime'>2026-12-16T08:00:01.0000000Z</Data><Data Name='WakeTime'>2026-12-16T09:00:00.0000000Z</Data>"),
    ev(KG, 13, "2026-12-16T18:30:00.0000000Z"),
    ev(KG, 12, "2026-12-17T03:00:00.0000000Z"),
    ev("Microsoft-Windows-Security-Auditing", 4624, "2026-12-17T03:01:00.0000000Z"),   # not one of ours: ignored
]) + "</Events>"
NOW = datetime(2026, 12, 17, 7, 0, tzinfo=timezone.utc)      # 12:00 PKT
TICK = 4 * 3600 * 1000                                       # 4 h since start


def test_events_are_read_and_wake_time_used():
    events = core.parse_events(LOG)
    assert [e.kind for e in events] == ["on", "off", "on", "off", "on"]
    assert events[2].time == datetime(2026, 12, 16, 9, 0, tzinfo=timezone.utc)     # WakeTime, not log time
    assert core.parse_time("2026-12-16T08:00:00.5000000Z") == datetime(2026, 12, 16, 8, 0, 0, 500000, tzinfo=timezone.utc)
    no_root = LOG.replace("<Events>", "").replace("</Events>", "")
    assert len(core.parse_events(no_root)) == 5


def test_daily_totals_worked_by_hand():
    res = core.run({"days": "2", "view": core.DAILY}, NOW, TICK, 3 * 3600 * 10_000_000, LOG, PKT)
    rows = {r[0]: (r[1], r[2]) for r in res.rows}
    # 16 Dec: 09:00-13:00 (4 h) + 14:00-23:30 (9 h 30) = 13 h 30
    assert rows["Wed 16 Dec 2026"] == ("13 h 30 min", 2)
    # 17 Dec: 08:00-12:00 = 4 h
    assert rows["Thu 17 Dec 2026"] == ("4 h 00 min", 1)
    items = dict(res.items)
    assert items["On today"] == "4 h 00 min"
    assert items["On in the last 2 days"] == "17 h 30 min (average 8 h 45 min a day)"
    assert items["Uptime"].startswith("4 h 00 min")
    assert items["Started"] == "Thu 17 Dec 2026, 08:00"
    assert items["Awake since start"].startswith("3 h 00 min")


def test_period_crossing_midnight_is_split_between_days():
    p = core.Period(datetime(2026, 12, 16, 17, 0, tzinfo=timezone.utc), datetime(2026, 12, 16, 21, 0, tzinfo=timezone.utc), "x")
    # 22:00 PKT to 02:00 PKT next day: 2 h on each day
    split = core.split_by_day(p, PKT)
    assert sorted(split.values()) == [7200, 7200]


def test_crash_period_is_listed_but_not_counted_and_missing_sleep_uses_wake_data():
    log = "<Events>" + "".join([
        ev(KG, 12, "2026-12-17T01:00:00.0000000Z"),
        ev(KG, 12, "2026-12-17T03:00:00.0000000Z"),                       # no shutdown before: crash
        ev(KP, 41, "2026-12-17T03:00:30.0000000Z"),
        ev(PT, 1, "2026-12-17T05:00:00.0000000Z",                          # sleep event missing
           "<Data Name='SleepTime'>2026-12-17T04:00:00.0000000Z</Data><Data Name='WakeTime'>2026-12-17T05:00:00.0000000Z</Data>"),
    ]) + "</Events>"
    res = core.run({"days": "1", "view": core.PERIODS, "clock12": True}, NOW, TICK, None, log, PKT)
    assert [r[3] for r in res.rows] == ["still on", "went to sleep", "ended unexpectedly (crash, power cut or end not logged)"]
    assert res.rows[1][:3] == ["Thu 17 Dec 2026, 8:00 AM", "Thu 17 Dec 2026, 9:00 AM", "1 h 00 min"]
    assert dict(res.items)["On today"] == "3 h 00 min"          # 08:00-09:00 + 10:00-12:00; crash period not counted
    assert "is not counted" in res.note


def test_pc_already_on_when_the_window_starts():
    # 2 days = events from 12:00 PKT on 15 Dec; the first event read is going to sleep at 13:00 PKT on 16 Dec,
    # with no start before it, so the PC was on all of 16 Dec until then
    log = "<Events>" + ev(KP, 42, "2026-12-16T08:00:00.0000000Z") + ev(KG, 12, "2026-12-17T03:00:00.0000000Z") + "</Events>"
    res = core.run({"days": "2", "view": core.DAILY}, NOW, TICK, None, log, PKT)
    rows = {r[0]: r[1] for r in res.rows}
    assert rows["Wed 16 Dec 2026"] == "13 h 00 min"      # 00:00-13:00 PKT
    assert rows["Thu 17 Dec 2026"] == "4 h 00 min"


@pytest.mark.parametrize("days", ["0", "61", "abc", "2.5", ""])
def test_bad_days_are_refused(days):
    with pytest.raises(InputError):
        core.run({"days": days, "view": core.DAILY}, NOW, TICK, None, LOG, PKT)


def test_empty_log_and_bad_xml():
    res = core.run({"days": "3", "view": core.EVENTS}, NOW, TICK, None, "", PKT)
    assert res.rows == [] and "no start or sleep events" in res.note
    assert dict(res.items)["On today"] == "4 h 00 min"        # from the uptime counter: started 08:00 PKT
    with pytest.raises(InputError, match="unreadable"):
        core.parse_events("<Events><Event>")
    assert "timediff(@SystemTime) <= 604800000" in core.query(7)
    # started 4 h ago but slept 1 h of it: only the 3 awake hours count
    res = core.run({"days": "1", "view": core.DAILY}, NOW, TICK, 3 * 3600 * 10_000_000, "", PKT)
    assert dict(res.items)["On today"] == "3 h 00 min"
