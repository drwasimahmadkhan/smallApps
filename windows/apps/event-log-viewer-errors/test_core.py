import base64
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

NOW = datetime(2026, 12, 17, 6, 0, 0, tzinfo=timezone.utc)
PKT = timezone(timedelta(hours=5))          # Pakistan time, UTC+5
EVENTS = [
    {"Time": "2026-12-17T05:30:00Z", "Id": 41, "Level": 1, "ProviderName": "Microsoft-Windows-Kernel-Power",
     "LogName": "System", "Message": "The system has rebooted without cleanly shutting down first."},
    {"Time": "2026-12-17T05:30:05Z", "Id": 6008, "Level": 2, "ProviderName": "EventLog", "LogName": "System",
     "Message": "The previous system shutdown at 10:12:44 AM on 12/17/2026 was unexpected."},
    {"Time": "2026-12-16T20:00:00Z", "Id": 10016, "Level": 2, "ProviderName": "Microsoft-Windows-DistributedCOM",
     "LogName": "System", "Message": "The application-specific permission settings do not grant Local Activation."},
    {"Time": "2026-12-15T09:00:00.1234567Z", "Id": 10016, "Level": 2, "ProviderName": "Microsoft-Windows-DistributedCOM",
     "LogName": "System", "Message": "The application-specific permission settings do not grant Local Activation."},
    {"Time": "2026-12-14T12:00:00Z", "Id": 7, "Level": 2, "ProviderName": "disk", "LogName": "System",
     "Message": "The device, \\Device\\Harddisk0\\DR0, has a bad block."},
    {"Time": "2026-12-16T10:00:00Z", "Id": 1014, "Level": 3, "ProviderName": "Microsoft-Windows-DNS-Client",
     "LogName": "System", "Message": "Name resolution for the name example.com timed out."},
    {"Time": "2026-12-01T00:00:00Z", "Id": 41, "Level": 1, "ProviderName": "Microsoft-Windows-Kernel-Power",
     "LogName": "System", "Message": "Older than a week."},
    {"Time": "2026-12-13T08:00:00Z", "Id": 19, "Level": 2, "ProviderName": "Microsoft-Windows-WHEA-Logger",
     "LogName": "System", "Message": "A corrected hardware error has occurred."},
    {"Time": "2026-12-12T00:00:00Z", "Id": 7031, "Level": 2, "ProviderName": "Service Control Manager",
     "LogName": "System", "Message": None},
]


def fake(events=EVENTS, error="", code=0, raw=None):
    calls = []

    def runner(args):
        calls.append(args)
        return code, raw if raw is not None else json.dumps({"events": events, "error": error}), ""
    runner.calls = calls
    return runner


def test_last_week_of_errors_by_hand():
    r = fake()
    res = core.run({"log": core.SYSTEM, "level": core.ERRORS, "days": "7", "max": "500", "group": False}, r, NOW, PKT)
    items = dict(res.items)
    assert items["Events"] == "7 in the last 7 days"            # the warning and the 1 December event are left out
    assert items["Critical / errors / warnings"] == "1 / 6 / 0"
    assert items["Unexpected shutdowns"] == "2"                  # Kernel-Power 41 + EventLog 6008
    assert items["Disk warnings"] == "1"
    assert items["Most frequent"] == "DistributedCOM 10016 (2 times)"
    assert items["Latest"] == "29 min ago"                       # 05:30:05 -> 06:00:00 UTC
    # 05:30:05 UTC is 10:30 in Pakistan (UTC+5)
    assert res.rows[0] == ["2026-12-17 10:30", "Error", "EventLog", "6008", "System",
                           "The previous shutdown was unexpected (power loss or a crash). Windows: The previous "
                           "system shutdown at 10:12:44 AM on 12/17/2026 was unexpected."]
    assert res.rows[1][2:4] == ["Kernel-Power", "41"] and "load-shedding" in res.rows[1][5]
    assert res.rows[-1][5].endswith("Windows: (Windows has no message text for this event)")
    assert res.rows[-2][5].startswith("The hardware reported an error")        # any WHEA-Logger event
    script = base64.b64decode(r.calls[0][-1]).decode("utf-16-le")
    assert "LogName = @('System')" in script and "Level = @(1,2)" in script and "AddHours(-168.00)" in script


def test_grouped_repeats_warnings_and_search():
    res = core.run({"group": True}, fake(), NOW, PKT)
    assert res.rows[0] == ["2", "2026-12-17 01:00", "Error", "DistributedCOM", "10016",
                           "A permissions note from a Windows component; Microsoft says it is safe to ignore."]
    assert [r[3] for r in res.rows[1:]] == ["EventLog", "Kernel-Power", "disk", "WHEA-Logger", "Service Control Manager"]
    warn = core.run({"level": core.WARNINGS, "log": core.BOTH}, fake(), NOW, PKT)
    assert dict(warn.items)["Critical / errors / warnings"] == "1 / 6 / 1"
    disk = core.run({"search": " DISK ", "group": False}, fake(), NOW, PKT)
    assert [r[3] for r in disk.rows] == ["7"]
    day = core.run({"days": "1"}, fake(), NOW, PKT)
    assert dict(day.items)["Events"] == "3 in the last 1 day"


def test_empty_log_limits_and_odd_values():
    res = core.run({}, fake(events=None), NOW, PKT)
    assert res.rows == [] and res.note.startswith("No matching events: good news")
    assert dict(res.items)["Most frequent"] == "—"
    many = core.run({"max": "10"}, fake(events=EVENTS * 2), NOW, PKT)
    assert "Only the newest 10 events were read" in many.note
    odd = [{"Time": "yesterday", "Id": 1, "Level": 2}, {"Time": "2026-12-17T01:00:00Z", "Id": "x", "Level": 2},
           {"Time": "2026-12-17T01:00:00Z", "Id": 5, "Level": 4}]
    assert core.run({}, fake(events=odd), NOW, PKT).rows == []    # unreadable time, bad ID, information level
    assert core.parse_time("2026-02-30T00:00:00Z") is None


def test_bad_options_and_failures_are_refused_kindly():
    r = fake()
    with pytest.raises(InputError, match="at most 90"):
        core.run({"days": "365"}, r, NOW, PKT)
    with pytest.raises(InputError, match="valid number"):
        core.run({"days": "a week"}, r, NOW, PKT)
    with pytest.raises(InputError, match="whole number"):
        core.run({"max": "50.5"}, r, NOW, PKT)
    with pytest.raises(InputError, match="Choose which log"):
        core.run({"log": "Security"}, r, NOW, PKT)
    with pytest.raises(InputError, match="too long"):
        core.run({"search": "x" * 200}, r, NOW, PKT)
    assert r.calls == []
    with pytest.raises(InputError, match="could not read the event log: Attempted to perform an unauthorized"):
        core.run({}, fake(error="Attempted to perform an unauthorized operation."), NOW, PKT)
    with pytest.raises(InputError, match="could not read"):
        core.run({}, fake(raw="Get-WinEvent : not found"), NOW, PKT)
