import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
PKT = timezone(timedelta(hours=5))
CU = "2026-12 Cumulative Update for Windows 11 Version 24H2 for x64-based Systems (KB5048667)"
NET = "2026-11 Cumulative Update for .NET Framework 3.5 and 4.8.1 for Windows 11, version 24H2 for x64 (KB5045934)"
DEFS = ("Security Intelligence Update for Microsoft Defender Antivirus - KB2267602 (Version 1.421.123.0) - "
        "Current Channel (Broad)")
# 0x80070643 = 2147944003; as the signed 32-bit number PowerShell prints: 2147944003 - 4294967296 = -2147023293
E643 = -2147023293
HISTORY = json.dumps([
    {"Date": "2026-12-10T05:30:00Z", "Title": CU, "Operation": 1, "ResultCode": 2, "HResult": 0},
    {"Date": "2026-12-09T20:00:00Z", "Title": CU, "Operation": 1, "ResultCode": 4, "HResult": E643},
    {"Date": "2026-12-17T03:00:00Z", "Title": DEFS, "Operation": 1, "ResultCode": 2, "HResult": 0},
    {"Date": "2026-12-01T04:00:00Z", "Title": NET, "Operation": 1, "ResultCode": 4, "HResult": E643},
    {"Date": "2026-08-01T09:00:00Z", "Title": "Intel Corporation - Display - 31.0.101.4502", "Operation": 1,
     "ResultCode": 2, "HResult": 0},
    {"Date": "1899-12-30T00:00:00Z", "Title": "Windows Malicious Software Removal Tool x64 - v5.130 (KB890830)",
     "Operation": 1, "ResultCode": 2, "HResult": 0},
])
HOTFIX = json.dumps({"value": [
    {"HotFixID": "KB5048667", "Description": "Security Update", "InstalledOn": "2026-12-10"},
    {"HotFixID": "KB5044033", "Description": "Update", "InstalledOn": "11/20/2026"},
    {"HotFixID": "KB5000001", "Description": "Update", "InstalledOn": ""},
], "Count": 3})


def fetch(source):
    return HISTORY if source == core.HISTORY else HOTFIX


def pk(d):
    return d.astimezone(PKT)


def test_titles_kinds_and_error_codes():
    assert core.kb_of(CU) == "KB5048667" and core.kb_of("no number here") == ""
    assert core.kind_of(CU) == "Cumulative update"
    assert core.kind_of(NET) == ".NET Framework"
    assert core.kind_of(DEFS) == "Defender definitions"
    assert core.kind_of("Intel Corporation - Display - 31.0.101.4502") == "Driver"
    assert core.kind_of("Feature update to Windows 11, version 24H2") == "Feature update"
    assert core.hresult(E643) == 0x80070643
    assert core.explain(0x80070643).startswith("0x80070643: the installer stopped")
    assert core.explain(0x80241234) == "0x80241234" and core.explain(0) == ""


def test_dates_in_all_three_forms():
    # 1,797,501,600,000 ms after 1970-01-01 = 2026-12-17 10:00 UTC (20804 days + 10 h, worked out by hand)
    assert core.parse_when("/Date(1797501600000)/") == (datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc), None)
    assert core.parse_when("2026-12-10") == (None, date(2026, 12, 10))
    assert core.parse_when("11/20/2026") == (None, date(2026, 11, 20))
    assert core.parse_when("1899-12-30T00:00:00Z") == (None, None)
    assert core.parse_when("/Date(-62135596800000)/") == (None, None)      # .NET DateTime.MinValue, 0001-01-01
    assert core.parse_when("2026-02-30T00:00:00Z") == (None, None)


def test_history_hides_definitions_and_marks_retried_failures():
    res = core.run({"source": core.HISTORY, "show": core.NO_DEFS, "days": "90"}, fetch, NOW, pk)
    items = dict(res.items)
    # 6 records: definitions hidden, the August driver is older than 90 days -> CU ok, CU failed, .NET failed,
    # and the tool with no date (kept, sorted last)
    assert items["Updates shown"] == "4 of 6 (last 90 days)"
    assert items["Failed and not installed since"] == "1"            # only .NET: the CU failure was retried
    assert items["Last Windows cumulative update"] == "2026-12-10 (KB5048667), 7 days ago"
    assert items["Latest Defender definitions"] == "2026-12-17 08:00"
    assert res.rows[0][:4] == ["2026-12-10 10:30", "KB5048667", "Cumulative update", "Succeeded"]
    assert res.rows[1][0] == "2026-12-10 01:00" and res.rows[1][3] == "Failed (installed later)"
    assert res.rows[2][1] == "KB5045934" and res.rows[2][5].startswith("0x80070643")
    assert res.rows[3][0] == "(no date)"


def test_failed_filter_longer_period_and_late_warning():
    failed = core.run({"source": core.HISTORY, "show": core.FAILED, "days": "30"}, fetch, NOW, pk)
    assert [r[1] for r in failed.rows] == ["KB5048667", "KB5045934"]
    year = core.run({"source": core.HISTORY, "show": core.ALL, "days": "365", "search": "intel corp"}, fetch, NOW, pk)
    assert len(year.rows) == 1 and year.rows[0][2] == "Driver"
    later = datetime(2027, 2, 1, 12, 0, tzinfo=timezone.utc)   # 21 days of Dec + 31 of Jan + 1 = 53 days later
    late = core.run({"source": core.HISTORY, "days": "365"}, fetch, later, pk)
    assert dict(late.items)["Last Windows cumulative update"].endswith("53 days ago")
    assert "53 days ago" in late.note


def test_hotfix_source_reads_powershell_51_wrapper():
    res = core.run({"source": core.HOTFIX, "show": core.ALL, "days": "60"}, fetch, NOW, pk)
    assert [r[0] for r in res.rows] == ["2026-12-10", "2026-11-20", "(no date)"]
    assert res.rows[0][2] == "Security update" and res.rows[0][3] == "Installed"
    assert dict(res.items)["Succeeded"] == "3"


def test_bad_input_and_bad_output_are_refused_kindly():
    with pytest.raises(InputError, match="valid number"):
        core.run({"days": "ninety"}, fetch, NOW)
    with pytest.raises(InputError, match="at least 1"):
        core.run({"days": "0"}, fetch, NOW)
    with pytest.raises(InputError, match="at most 3650"):
        core.run({"days": "99999"}, fetch, NOW)
    with pytest.raises(InputError, match="unreadable"):
        core.run({}, lambda s: "{not json", NOW)
    with pytest.raises(InputError, match="no update records"):
        core.run({}, lambda s: "", NOW)
    with pytest.raises(InputError, match="Choose which"):
        core.run({"show": "Everything!"}, fetch, NOW)
