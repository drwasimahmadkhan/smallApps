from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NS = 10 ** 9
NOW = 1_797_465_600 * NS  # 2026-12-17 00:00:00 UTC: 2025-01-01 is 1,735,689,600, + 365 days, + 350 days


def run(values, **kw):
    v = {"values": values, "unit": "Auto", "zone": "+05:00", "order": core.ORDERS[0]}
    v.update(kw)
    return app.compute(v, now_ns=NOW)


def test_well_known_epochs_by_hand():
    r = run("0\n1234567890\n2147483647\n2000000000")
    utc = [row[4] for row in r.rows]
    assert utc == ["1970-01-01 00:00:00 UTC", "2009-02-13 23:31:30 UTC",  # the famous "1234567890" moment
                   "2038-01-19 03:14:07 UTC",                              # the 32-bit limit (year 2038 problem)
                   "2033-05-18 03:33:20 UTC"]
    assert r.rows[0][5:7] == ["1970-01-01 05:00:00 +05:00", "Thursday"]  # 1 January 1970 was a Thursday
    assert r.rows[0][8] == "116444736000000000"  # FILETIME of 1970: 11,644,473,600 s x 10^7
    assert r.rows[0][7] == "25569.208333"        # Excel: 1970-01-01 is day 25569, + 5 h = 5/24 = 0.208333
    assert dict(r.items)["Lines converted"] == "4"


def test_milliseconds_fractions_and_excel():
    r = run("1700000000123")
    items = dict(r.items)
    # 1,700,000,000 s = 19,675 days + 80,000 s (22:13:20) after 1970-01-01 -> 2023-11-14 22:13:20 UTC
    assert items["UTC"] == "2023-11-14 22:13:20.123 UTC" and items["Unix seconds"] == "1700000000.123"
    assert items["In +05:00"] == "2023-11-15 03:13:20.123 +05:00 (Wednesday)"
    assert r.rows[0][1] == "Unix milliseconds"
    # Excel at +05:00: 25569 + (1,700,000,000.123 + 18,000) / 86,400 = 45245.1342606...
    assert items["Excel date number"] == "45245.134261"
    assert run("1700000000", unit="Milliseconds").rows[0][4] == "1970-01-20 16:13:20 UTC"  # 1,700,000 s
    assert run("-1.5", zone="UTC").rows[0][2:5] == ["-1.5", "-1500", "1969-12-31 23:59:58.5 UTC"]


def test_dates_back_to_epoch_in_zones():
    # 2026-12-17 14:30 in Pakistan (+05:00) is 09:30 UTC = 1,797,465,600 + 9.5 x 3,600 = 1,797,499,800
    for text in ("17/12/2026 2:30 PM", "2026-12-17 14:30", "2026-12-17T09:30:00Z", "17 Dec 2026 14:30",
                 "Thu, 17 Dec 2026 09:30:00 +0000", "2026-12-17 13:30+04:00"):
        r = run(text)
        assert r.rows[0][2] == "1797499800", text
        assert r.rows[0][9] == "in 9 hours 30 minutes"
    assert run("12/17/2026 14:30", order=core.ORDERS[1]).rows[0][2] == "1797499800"
    assert run("2026-12-17 09:30", zone="UTC").rows[0][2] == "1797499800"
    assert run("2026-12-17 15:00", zone="+05:30").rows[0][2] == "1797499800"  # India is half an hour ahead
    assert run("2026-12-17T09:30:00.25Z").rows[0][3] == "1797499800250"
    # one day before NOW, and 400 days before
    assert core.relative(NOW - 86400 * NS, NOW) == "1 day ago"
    assert core.relative(NOW - 400 * 86400 * NS, NOW) == "400 days (about 13 months) ago"


def test_edges_years_1_and_9999():
    # 12 digits are read as milliseconds by Auto (100,000,000,000 ms = 1,157 days + 35,200 s -> 1973-03-03 09:46:40)
    assert run("100000000000", zone="UTC").rows[0][4] == "1973-03-03 09:46:40 UTC"
    assert run("253402300799", zone="UTC", unit="Seconds").rows[0][4] == "9999-12-31 23:59:59 UTC"
    assert run("-62135596800", zone="UTC").rows[0][4] == "0001-01-01 00:00:00 UTC"
    r = run("-62135596800", zone="UTC")
    assert r.rows[0][7].startswith("n/a") and r.rows[0][8] == "n/a (before 1601)"
    # 9999-12-31 at +05:00 is still a valid moment, only the zone view of the very last seconds runs past 9999
    assert run("9999-12-31 23:59:59").rows[0][4] == "9999-12-31 18:59:59 UTC"


def test_bad_input_refused_with_friendly_message():
    with pytest.raises(InputError, match="Type a Unix timestamp"):
        run("  \n ")
    with pytest.raises(InputError, match="neither a number nor a date"):
        run("next friday")
    with pytest.raises(InputError, match="not a real date"):
        run("2026-02-30")
    with pytest.raises(InputError, match="Line 2: .*hour must be 1 to 12"):
        run("0\n17/12/2026 14:30 PM")
    with pytest.raises(InputError, match="years 1 to 9999"):
        run("99999999999999999999999", unit="Seconds")
    with pytest.raises(InputError, match="offset from UTC"):
        run("0", zone="Karachi")
    with pytest.raises(InputError, match="-12:00 to \\+14:00"):
        run("0", zone="+15:00")
    with pytest.raises(InputError, match="too long"):
        run("1" * 50)
