from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def conv(when, city, cities, hours="09:00-17:00", style="24-hour"):
    return core.convert(when, city, cities, hours, style)


def times(r):
    return {row[0]: (row[1], row[2]) for row in r.rows}


def test_new_york_noon_in_july_worked_by_hand():
    # New York in July is on summer time, UTC-4: 12:00 EDT = 16:00 UTC.
    # Karachi UTC+5 -> 21:00; London BST UTC+1 -> 17:00; Dubai UTC+4 -> 20:00;
    # Sydney is in winter (AEST, UTC+10) -> 02:00 the next day.
    r = conv("2026-07-01 12:00", "New York", "Karachi\nLondon\nDubai\nSydney")
    t = times(r)
    assert t["New York"] == ("Wed 01 Jul", "12:00")
    assert t["Karachi"] == ("Wed 01 Jul", "21:00")
    assert t["London"] == ("Wed 01 Jul", "17:00")
    assert t["Dubai"] == ("Wed 01 Jul", "20:00")
    assert t["Sydney"] == ("Thu 02 Jul", "02:00")
    assert r.items[0] == ("UTC", "Wed 01 Jul 2026 16:00")
    assert [row[3] for row in r.rows][:2] == ["UTC-4", "UTC+5"]
    # 21:00 in Karachi, 02:00 in Sydney and 20:00 in Dubai are outside 09:00-17:00; New York and London (17:00 is the end) too
    assert r.items[2] == ("Within working hours", "1 of 5 cities")


def test_us_clock_change_8_march_2026():
    # 2026: 1 March is a Sunday, so the second Sunday is 8 March; New York springs forward at 02:00 EST = 07:00 UTC.
    before = times(conv("2026-03-08 10:00", "Karachi", "New York"))   # 05:00 UTC -> still EST (UTC-5)
    after = times(conv("2026-03-08 13:00", "Karachi", "New York"))    # 08:00 UTC -> EDT (UTC-4)
    assert before["New York"] == ("Sun 08 Mar", "00:00")
    assert after["New York"] == ("Sun 08 Mar", "04:00")
    with pytest.raises(InputError, match="does not exist"):
        conv("2026-03-08 02:30", "New York", "Karachi")
    # 1 Nov 2026 01:30 happens twice in New York; the first (EDT, 05:30 UTC) is used -> 10:30 in Karachi
    r = conv("2026-11-01 01:30", "New York", "Karachi")
    assert times(r)["Karachi"] == ("Sun 01 Nov", "10:30")
    assert "happens twice" in r.note


def test_europe_australia_and_half_hour_zones():
    # Europe changes on the last Sunday of March (29 March 2026) at 01:00 UTC: 01:30 London does not exist.
    assert times(conv("2026-03-29 00:30", "London", "Karachi"))["Karachi"][1] == "05:30"
    assert times(conv("2026-03-29 02:30", "London", "Karachi"))["Karachi"][1] == "06:30"
    with pytest.raises(InputError):
        conv("2026-03-29 01:30", "London", "Karachi")
    # Sydney summer time ends on the first Sunday of April (5 April 2026) at 03:00 AEDT = 16:00 UTC on 4 April
    assert times(conv("2026-04-04 20:00", "Karachi", "Sydney"))["Sydney"] == ("Sun 05 Apr", "02:00")
    assert times(conv("2026-04-04 22:00", "Karachi", "Sydney"))["Sydney"] == ("Sun 05 Apr", "03:00")
    # 12:00 in Karachi = 07:00 UTC: Delhi 12:30, Kathmandu 12:45, Tehran 10:30, Kabul 11:30
    t = times(conv("18-12-2026 12:00 pm", "Lahore", "India, Nepal, Iran, Afghanistan"))
    assert [t[c][1] for c in ("Delhi", "Kathmandu", "Tehran", "Kabul")] == ["12:30", "12:45", "10:30", "11:30"]


def test_bad_input_is_refused_with_a_message():
    with pytest.raises(InputError, match="not in the list"):
        conv("2026-12-18 15:00", "Karachi", "Cairo")
    with pytest.raises(InputError, match="2025 to 2099"):
        conv("2020-12-18 15:00", "Karachi", "London")
    with pytest.raises(InputError, match="not a real date"):
        conv("31-02-2026 10:00", "Karachi", "London")
    with pytest.raises(InputError, match="Working hours"):
        conv("2026-12-18 15:00", "Karachi", "London", hours="9 to")
    with pytest.raises(InputError, match="at least one city"):
        conv("2026-12-18 15:00", "Karachi", " \n ,")
    with pytest.raises(InputError):
        conv("tomorrow", "Karachi", "London")


def test_twelve_hour_clock_night_shift_and_empty_time_means_now():
    r = core.convert("", "Karachi", "London", "22:00-06:00", "12-hour",
                     now_utc=datetime(2026, 12, 17, 18, 40, 15, tzinfo=timezone.utc))
    t = times(r)
    assert t["Karachi"] == ("Thu 17 Dec", "11:40 pm")   # 18:40 UTC + 5 h
    assert t["London"] == ("Thu 17 Dec", "6:40 pm")     # GMT in December
    assert [row[6] for row in r.rows] == ["yes", "no"]  # 23:40 is inside a 22:00-06:00 shift


def test_live_view_ticks_from_the_given_time():
    view = core.make_view({"cities": "London\nKarachi\nNew York", "from_city": "Karachi", "style": "24-hour"})
    assert [z.name for z in view.zones] == ["Karachi", "London", "New York"]
    t = Tick(0.0, datetime(2026, 12, 17, 9, 0, 5, tzinfo=timezone.utc), datetime(2026, 12, 17, 14, 0, 5))
    d = view.render(t)
    assert d.big == "14:00:05"
    assert d.sub.startswith("Karachi · Thursday 17 December 2026 · UTC+5")
    assert d.lines[0].split()[:5] == ["London", "Thu", "17", "Dec", "09:00"]
    assert d.lines[1].split()[:5] == ["New", "York", "Thu", "17", "Dec"] and "04:00" in d.lines[1]
    view.press("format", t)
    assert view.render(t).big == "2:00:05 pm"


def test_rules_match_the_iana_database_where_it_is_installed():
    zoneinfo = pytest.importorskip("zoneinfo")
    try:
        zoneinfo.ZoneInfo("Europe/London")
    except Exception:
        pytest.skip("no time-zone database on this machine (normal on Windows without tzdata)")
    checked = 0
    for z in core.ZONES:
        zi = zoneinfo.ZoneInfo(z.iana)
        instants = [datetime(y, m, 1, 12, tzinfo=timezone.utc) for y in (2025, 2027, 2031) for m in range(1, 13)]
        if z.rule:  # every hour around every Sunday of the months when clocks change
            for y in range(2025, 2033):
                for m in (3, 4, 9, 10, 11):
                    d = datetime(y, m, 1, tzinfo=timezone.utc)
                    while d.month == m:
                        if d.weekday() == 6:
                            instants += [d + timedelta(hours=h) for h in range(-24, 48)]
                        d += timedelta(days=1)
        for utc in instants:
            want = int(utc.astimezone(zi).utcoffset().total_seconds() // 60)
            assert core.offset(z, utc) == want, (z.name, utc)
            checked += 1
    assert checked > 50000
