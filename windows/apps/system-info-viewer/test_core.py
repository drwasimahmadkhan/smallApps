import base64
import json
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

GIB = 1024 ** 3
NOW = datetime(2026, 12, 17, 10, 30, 0)

# What the PowerShell script prints on a Windows 11 laptop (one CPU, so cpu is still a list thanks to @(...);
# one GPU written as a plain object, as ConvertTo-Json does for a single item).
SAMPLE = {
    "os": {"Caption": "Microsoft Windows 11 Pro", "Version": "10.0.22631", "BuildNumber": "22631",
           "OSArchitecture": "64-bit", "CSName": "ALI-LAPTOP", "TotalVisibleMemorySize": 16577440,
           "FreePhysicalMemory": 4144360, "InstallDate": "2024-03-05T11:20:00",
           "LastBootUpTime": "2026-12-10T08:00:00"},
    "release": {"DisplayVersion": "23H2", "ReleaseId": "2009", "UBR": 4602},
    "cs": {"Manufacturer": "Dell Inc.", "Model": "Latitude 5420", "TotalPhysicalMemory": 16975298560},
    "cpu": [{"Name": "11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz  ", "NumberOfCores": 4,
             "NumberOfLogicalProcessors": 8, "MaxClockSpeed": 2419, "LoadPercentage": 7}],
    "mem": [{"Capacity": 8 * GIB, "Speed": 3200, "ConfiguredClockSpeed": 3200, "SMBIOSMemoryType": 26,
             "Manufacturer": "Samsung", "DeviceLocator": "DIMM A"},
            {"Capacity": 8 * GIB, "Speed": 3200, "ConfiguredClockSpeed": 3200, "SMBIOSMemoryType": 26,
             "Manufacturer": "Samsung", "DeviceLocator": "DIMM B"}],
    "slots": [{"MemoryDevices": 2}],
    "disks": [{"DeviceID": "D:", "DriveType": 3, "FileSystem": "NTFS", "Size": 1024 * GIB, "FreeSpace": 600 * GIB,
               "VolumeName": "Data"},
              {"DeviceID": "C:", "DriveType": 3, "FileSystem": "NTFS", "Size": 500 * GIB, "FreeSpace": 25 * GIB,
               "VolumeName": "Windows"},
              {"DeviceID": "E:", "DriveType": 2, "FileSystem": "FAT32", "Size": 16 * GIB, "FreeSpace": 2 * GIB,
               "VolumeName": "USB"}],
    "gpu": {"Name": "Intel(R) Iris(R) Xe Graphics", "DriverVersion": "31.0.101.4502"},
    "bios": {"SMBIOSBIOSVersion": "1.21.0", "Manufacturer": "Dell Inc."},
}


def fake(text, code=0):
    calls = []

    def runner(args):
        calls.append(args)
        return code, text, ""
    runner.calls = calls
    return runner


def table(res):
    return {(r[0], r[1]): r[2] for r in res.rows}


def test_windows_11_laptop_details_by_hand():
    r = fake(json.dumps(SAMPLE))
    res = core.run({"show": core.ALL, "drives": core.LOCAL, "units": core.BINARY, "low_space": "10"}, r, NOW)
    items = dict(res.items)
    assert items["Windows"] == "Windows 11 Pro 23H2 (64-bit, build 22631.4602)"
    assert items["CPU"] == "11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz (4 cores, 8 threads)"
    # 16577440 KB usable, 4144360 KB free -> 12433080 KB used = exactly 75%
    assert items["RAM"] == "16.0 GB, 75% in use"
    assert items["Running for"] == "7 days 2 h 30 min"        # 10 Dec 08:00 -> 17 Dec 10:30
    t = table(res)
    assert t[("CPU", "Base speed")] == "2.42 GHz"
    assert t[("RAM", "In use now")] == "11.9 GB of 15.8 GB usable (75%)"
    assert t[("RAM", "DIMM A")] == "8.0 GB DDR4 3200 MT/s Samsung"
    assert t[("RAM", "Slots (as the BIOS reports)")] == "2 total, 0 free"
    # C: 25 of 500 GiB = 5% free -> warned; D: 600 of 1024 GiB = 58.6% -> 59%; the USB stick is left out
    assert t[("Disk", "C: Windows")] == "25.0 GB free of 500.0 GB (5% free), NTFS, Local disk"
    assert t[("Disk", "D: Data")] == "600.0 GB free of 1.0 TB (59% free), NTFS, Local disk"
    assert not any(k[1].startswith("E:") for k in t)
    assert "Drive C: is low on space" in res.note and "Drive D:" not in res.note
    assert t[("Graphics", "Intel(R) Iris(R) Xe Graphics")] == "driver 31.0.101.4502"
    # the script is passed base64 (UTF-16LE) so quotes in it cannot break the command line
    enc = r.calls[0][-1]
    assert "Win32_PhysicalMemory" in base64.b64decode(enc).decode("utf-16-le")
    assert r.calls[0][:2] == ["powershell.exe", "-NoProfile"]


def test_box_units_usb_drives_and_windows_10_warning():
    old = json.loads(json.dumps(SAMPLE))
    old["os"].update(Caption="Microsoft Windows 10 Home", BuildNumber="19045",
                     LastBootUpTime="/Date(1700000000000)/")       # older PowerShell date form = 14 Nov 2023 22:13:20
    old["release"] = {"ReleaseId": "2009", "UBR": 5247}
    old["cpu"] = old["cpu"][0]                                     # one CPU written as an object
    res = core.run({"show": core.ALL, "drives": core.ALL_DRIVES, "units": core.DECIMAL, "low_space": "0"},
                   fake(json.dumps(old)), datetime(2023, 11, 15, 0, 13, 20))
    items = dict(res.items)
    assert items["RAM"] == "17.2 GB, 75% in use"                  # 2 x 8 GiB = 17,179,869,184 bytes
    assert items["Running for"] == "2 h 0 min"
    assert items["CPU"].endswith("(4 cores, 8 threads)")
    t = table(res)
    assert t[("Disk", "E: USB")].endswith("FAT32, Removable (USB/SD)")
    assert t[("Disk", "C: Windows")].startswith("26.8 GB free of 536.9 GB")   # 25 GiB of 500 GiB in 1000-units
    assert "Windows 10 support ended on 14 October 2025" in res.note
    assert "low on space" not in res.note                          # 0% threshold = never warn
    long_up = core.run({}, fake(json.dumps(SAMPLE)), datetime(2026, 12, 25, 8, 0, 0))   # 15 days since boot
    assert "has not restarted for 15 days 0 h 0 min" in long_up.note and "use Restart" in long_up.note


def test_dates_and_missing_values_do_not_crash():
    assert core.parse_date("20261210080000.000000+300") == datetime(2026, 12, 10, 8, 0, 0)
    assert core.parse_date("2026-02-30T00:00:00") is None        # impossible date
    assert core.parse_date("") is None
    assert core.size(None, core.BINARY) == "—" and core.size(1536, core.BINARY) == "1.5 KB"
    bare = {"os": {"Caption": "Microsoft Windows 11 Home"}, "cpu": None, "mem": None, "disks": [
        {"DeviceID": "F:", "DriveType": 5, "Size": None, "FreeSpace": None}]}
    res = core.run({"drives": core.ALL_DRIVES}, fake(json.dumps(bare)), NOW)
    assert dict(res.items)["Running for"] == "—"
    assert table(res)[("Disk", "F:")] == "CD/DVD, no disk or size unknown"
    summary = core.run({"show": core.SUMMARY}, fake(json.dumps(SAMPLE)), NOW)
    assert summary.rows == [] and summary.columns == [] and len(summary.items) == 5


def test_bad_input_and_bad_output_are_refused_kindly():
    r = fake(json.dumps(SAMPLE))
    with pytest.raises(InputError, match="valid number"):
        core.run({"low_space": "ten"}, r, NOW)
    with pytest.raises(InputError, match="at most 100"):
        core.run({"low_space": "150"}, r, NOW)
    assert r.calls == []                                           # nothing ran for a bad option
    with pytest.raises(InputError, match="could not read"):
        core.run({}, fake("Get-CimInstance : Access denied"), NOW)
    with pytest.raises(InputError, match="PowerShell could not"):
        core.run({}, fake("", code=1), NOW)
    with pytest.raises(InputError, match="did not report"):
        core.run({}, fake("{}"), NOW)
