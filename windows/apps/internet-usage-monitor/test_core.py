import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

LOG = ("\ufeffTime,Adapter,Received bytes,Sent bytes,Boot\r\n"
       "2026-12-16 22:00:00,Wi-Fi,1000000000,100000000,2026-12-16T08:00:00Z\r\n"
       "2026-12-16 22:00:00,Ethernet,5000,5000,2026-12-16T08:00:00Z\r\n"
       "2026-12-17 02:00:00,Wi-Fi,1400000000,140000000,2026-12-16T08:00:00Z\r\n"
       "2026-12-17 09:00:00,Wi-Fi,300000000,10000000,2026-12-17T08:55:00Z\r\n"      # restarted: counted from 0
       "2026-12-17 11:00:00,Wi-Fi,1300000000,30000000,2026-12-17T08:55:00Z\r\n"
       "2026-12-17 11:00:00,Ethernet,999999999999,5000,2026-12-17T08:55:00Z\r\n")


class Fake:
    def __init__(self, now, stats=None):
        self.t, self.waits = now, []
        self.stats = stats or [{"Name": "Wi-Fi", "ReceivedBytes": 1500000000, "SentBytes": 40000000}]

    def stats_json(self):
        return json.dumps(self.stats)

    def boot_time(self):
        return "2026-12-17T08:55:00Z"

    def now(self):
        return self.t

    def wait(self, s):
        self.waits.append(s)
        self.t += timedelta(seconds=s)


def write_log(tmp_path, text=LOG):
    p = tmp_path / "usage.csv"
    p.write_bytes(text.encode("utf-8"))
    return p


def test_daily_usage_splits_midnight_and_handles_restart(tmp_path):
    readings = core.read_log(write_log(tmp_path))
    daily, counts = core.usage(readings, "wi-fi")
    # 22:00 -> 02:00 used 400,000,000 / 40,000,000; half the time (2 of 4 hours) was on the 16th
    assert daily[date(2026, 12, 16)] == [200_000_000, 20_000_000]
    # 17th: the other half (200M/20M) + 300M/10M after the restart + 1,000M/20M from 09:00 to 11:00
    assert daily[date(2026, 12, 17)] == [1_500_000_000, 50_000_000]
    assert counts[date(2026, 12, 17)] == 3
    assert core.size(1_550_000_000) == "1.44 GB" and core.size(220_000_000) == "209.81 MB"


def test_report_with_bundle_limit(tmp_path):
    p = write_log(tmp_path)
    res = core.run({"action": core.REPORT, "log": str(p), "limit": "2", "start_day": "1", "only": "Wi-Fi"},
                   Fake(datetime(2026, 12, 17, 12, 0)))
    items = dict(res.items)
    assert items["Used today"] == "1.44 GB"
    assert items["Used since 01 Dec (this bundle month)"] == "1.65 GB"       # 1,770,000,000 bytes
    assert items["Average per day this month"] == "99.29 MB"                  # 1,770,000,000 / 17 days
    assert items["Left of the monthly limit"] == "360.00 MB of 2 GB"          # 2,147,483,648 - 1,770,000,000
    assert items["At this rate, by 31 Dec"] == "3.01 GB (150% of the limit)"  # x 31 days / 17
    assert items["Adapters counted"] == "Wi-Fi"
    assert res.rows[0] == ["2026-12-17", "1.40 GB", "47.68 MB", "1.44 GB", 3]
    assert res.rows[1] == ["2026-12-16", "190.73 MB", "19.07 MB", "209.81 MB", 1]


def test_bundle_month_starts_on_the_renewal_day():
    assert core.cycle_start(date(2026, 12, 17), 20) == date(2026, 11, 20)
    assert core.cycle_start(date(2027, 1, 5), 20) == date(2026, 12, 20)
    assert core.cycle_start(date(2026, 12, 20), 20) == date(2026, 12, 20)
    assert core.next_cycle(date(2026, 12, 20)) == date(2027, 1, 20)


def test_reading_now_starts_a_log_and_recording_appends(tmp_path):
    p = tmp_path / "new log.csv"
    fake = Fake(datetime(2026, 12, 17, 12, 0, 5))
    res = core.run({"action": core.NOW, "log": str(p)}, fake)
    raw = p.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbfTime,Adapter,Received bytes,Sent bytes,Boot\r\n")
    assert b"2026-12-17 12:00:05,Wi-Fi,1500000000,40000000,2026-12-17T08:55:00Z" in raw
    assert dict(res.items)["Reading saved"] == "2026-12-17 12:00 for 1 adapter(s)"
    assert "at least two readings" in res.note
    rec = core.run({"action": core.RECORD, "log": str(p), "every": "10", "hours": "0.5"}, fake)
    assert fake.waits == [600, 600, 600]                    # 30 minutes / 10 = 3 waits, 4 readings
    assert len(core.read_log(p)) == 5 and dict(rec.items)["Readings taken"] == "4, every 10 min"
    assert core.describe({"action": core.RECORD, "every": "5", "hours": "8"}).startswith("Take 97 readings")


def test_bad_input_and_bad_logs_are_refused_with_a_message(tmp_path):
    p = write_log(tmp_path)
    fake = Fake(datetime(2026, 12, 17, 12, 0))
    with pytest.raises(InputError, match="at most 28"):
        core.run({"action": core.REPORT, "log": str(p), "start_day": "31"}, fake)
    with pytest.raises(InputError, match="valid number"):
        core.run({"action": core.REPORT, "log": str(p), "limit": "fifty"}, fake)
    with pytest.raises(InputError, match="at least 1"):
        core.run({"action": core.RECORD, "log": str(p), "every": "0"}, fake)
    with pytest.raises(InputError, match="not a .csv"):
        core.run({"action": core.NOW, "log": str(tmp_path / "usage.xlsx")}, fake)
    with pytest.raises(InputError, match="no log at"):
        core.run({"action": core.REPORT, "log": str(tmp_path / "none.csv")}, fake)
    bad = write_log(tmp_path, LOG + "2026-12-17 12:00:00,Wi-Fi,12.5e9,0,\r\n")
    with pytest.raises(InputError, match="Row 8 of usage.csv: Received bytes must be a whole number"):
        core.run({"action": core.NOW, "log": str(bad)}, fake)
    assert bad.read_bytes().count(b"\r\n") == 8                # nothing was added to the broken log
    with pytest.raises(InputError, match="no network adapters"):
        core.run({"action": core.NOW, "log": str(tmp_path / "x.csv")}, Fake(fake.t, stats=[{"Name": "x"}]))
