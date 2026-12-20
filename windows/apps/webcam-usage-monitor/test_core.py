from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

# 2026-12-17 10:00:00 UTC as a Windows FILETIME, worked out by hand:
# 1970-01-01 is 116444736000000000; 2026-12-17 is 20804 days after it (56 years with 14 leap days = 20454,
# plus 350 days of 2026), so 20804 * 86400 + 10 * 3600 = 1,797,501,600 seconds = 17,975,016,000,000,000 units.
T10 = 134419752000000000
SEC = 10_000_000                     # FILETIME units per second
NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
PKT = timezone(timedelta(hours=5))   # Pakistan time, no daylight saving


def rec(key, start=0, stop=0, value="Allow", store="webcam", scope="This user"):
    vals = {"Value": value}
    if start or stop:
        vals.update(LastUsedTimeStart=start, LastUsedTimeStop=stop)
    return {"store": store, "scope": scope, "key": key, "values": vals}


RECORDS = [
    {"store": "webcam", "scope": "This user", "key": "", "values": {"Value": "Allow"}},
    {"store": "microphone", "scope": "This user", "key": "", "values": {"Value": "Deny"}},
    rec("NonPackaged", value=""),
    rec(r"NonPackaged\C:#Program Files#Zoom#bin#Zoom.exe", T10, T10 + (45 * 60 + 30) * SEC),
    rec("Microsoft.WindowsCamera_8wekyb3d8bbwe", T10 + (118 * 60) * SEC, 0),            # 11:58, no stop yet
    rec(r"NonPackaged\C:#Users#Ali#AppData#Local#Old#cam.exe", T10 - 40 * 86400 * SEC, T10 - 40 * 86400 * SEC + 60 * SEC),
    rec("MSTeams_8wekyb3d8bbwe", T10 + 3600 * SEC, T10 + 5400 * SEC, store="microphone"),
    rec("Microsoft.SkypeApp_kzf8qxf38zg5c", value="Deny"),                               # never used
]


def test_filetime_matches_hand_worked_date_and_refuses_garbage():
    assert core.filetime(T10) == datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc)
    assert core.filetime(116444736000000000) == datetime(1970, 1, 1, tzinfo=timezone.utc)
    assert core.filetime(0) is None and core.filetime(-5) is None
    assert core.filetime(10 ** 20) is None and core.filetime("junk") is None and core.filetime(True) is None


def test_names_of_desktop_and_store_apps():
    assert core.app_name(r"NonPackaged\C:#Program Files#Zoom#bin#Zoom.exe") == \
        ("Zoom.exe", r"C:\Program Files\Zoom\bin\Zoom.exe")
    assert core.app_name("Microsoft.WindowsCamera_8wekyb3d8bbwe") == \
        ("Camera (Windows)", "Microsoft.WindowsCamera_8wekyb3d8bbwe")
    assert core.app_name("SomeVendor.CoolApp_abcdefghjk123")[0] == "SomeVendor.CoolApp"


def test_camera_list_newest_first_with_live_use_and_lengths():
    res = core.run({"device": core.CAMERA, "days": "0"}, RECORDS, NOW, lambda d: d.astimezone(PKT))
    items = dict(res.items)
    assert items["In use right now"] == "Camera (Windows) (camera)"
    assert items["Apps listed"] == "3"
    assert items["Camera access for apps"] == "Allowed"
    first, second = res.rows[0], res.rows[1]
    assert first[1] == "Camera (Windows)" and first[5] == "IN USE NOW" and first[4] == "for 2 min"
    assert first[2] == "2026-12-17 16:58:00"         # 11:58 UTC is 16:58 in Pakistan
    # Zoom: 10:00:00 to 10:45:30 UTC = 45 min 30 s, stopped 1 h 14 min 30 s before noon
    assert second[1] == "Zoom.exe" and second[4] == "45 min 30 s"
    assert second[3] == "2026-12-17 15:45:30" and second[5] == "Used 1 h 14 min ago"
    assert second[8] == r"C:\Program Files\Zoom\bin\Zoom.exe"


def test_days_filter_search_microphone_and_never_used():
    res = core.run({"device": core.CAMERA, "days": "30"}, RECORDS, NOW)
    assert [r[1] for r in res.rows] == ["Camera (Windows)", "Zoom.exe"]      # 40-day-old cam.exe left out
    mic = core.run({"device": core.MIC, "days": ""}, RECORDS, NOW)
    assert [r[1] for r in mic.rows] == ["Microsoft Teams"]
    assert mic.rows[0][4] == "30 min" and dict(mic.items)["Microphone access for apps"] == "Denied"
    both = core.run({"device": core.BOTH, "search": "skype", "never_used": True}, RECORDS, NOW)
    assert both.rows[0][5] == "Never used (permission only)" and both.rows[0][6] == "Denied"
    assert core.run({"device": core.BOTH, "search": "skype"}, RECORDS, NOW).rows == []


def test_old_start_without_stop_is_not_called_live():
    old = [rec("Crashy.App_aaaaaaaaaaaaa", T10 - 3 * 86400 * SEC, 0)]
    res = core.run({"device": core.CAMERA}, old, NOW)
    assert dict(res.items)["In use right now"] == "nothing"
    assert res.rows[0][5].startswith("Started, no stop recorded")
    restarted = [rec("App.X_bbbbbbbbbbbbb", T10 + 7000 * SEC, T10 + 60 * SEC)]   # stop older than the new start
    assert core.run({"device": core.CAMERA}, restarted, NOW).rows[0][5] == "IN USE NOW"


def test_bad_input_is_refused_with_a_message():
    with pytest.raises(InputError, match="valid number"):
        core.run({"device": core.CAMERA, "days": "abc"}, RECORDS, NOW)
    with pytest.raises(InputError, match="at least 0"):
        core.run({"device": core.CAMERA, "days": "-1"}, RECORDS, NOW)
    with pytest.raises(InputError, match="whole number"):
        core.run({"device": core.CAMERA, "days": "2.5"}, RECORDS, NOW)
    with pytest.raises(InputError, match="Choose Camera"):
        core.run({"device": "Speaker"}, RECORDS, NOW)
    with pytest.raises(InputError, match="Windows 10"):
        core.run({"device": core.CAMERA}, [], NOW)
