import json
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

# Run as administrator: an NVMe SSD with counters, a SATA hard disk whose own SMART check predicts failure,
# and a USB stick. PowerShell wrote the codes as numbers here (HealthStatus 0 = Healthy, MediaType 4 = SSD).
ADMIN = {
    "admin": True,
    "drives": [
        {"Index": 0, "Model": "Samsung SSD 980 500GB", "Status": "OK", "Size": 500105249280, "InterfaceType": "SCSI"},
        {"Index": 1, "Model": "WDC WD10EZEX-08WN4A0", "Status": "Pred Fail", "Size": 1000202273280,
         "InterfaceType": "IDE"},
        {"Index": 2, "Model": "SanDisk Cruzer", "Status": "OK", "Size": 32015679488, "InterfaceType": "USB"},
    ],
    "disks": [
        {"DeviceId": "0", "FriendlyName": "Samsung SSD 980 500GB", "MediaType": "4", "BusType": "17",
         "HealthStatus": "0", "OperationalStatus": ["2"], "Size": 500107862016,
         "Reliability": {"Temperature": 41, "Wear": 3, "PowerOnHours": 8766, "ReadErrorsUncorrected": 0,
                         "WriteErrorsUncorrected": 0}},
        {"DeviceId": "1", "FriendlyName": "WDC WD10EZEX-08WN4A0", "MediaType": "3", "BusType": "11",
         "HealthStatus": "1", "OperationalStatus": ["2", "5"], "Size": 1000204886016,
         "Reliability": {"Temperature": 52, "Wear": 0, "PowerOnHours": 43830, "ReadErrorsUncorrected": 12,
                         "WriteErrorsUncorrected": 0}},
        {"DeviceId": "2", "FriendlyName": "SanDisk Cruzer", "MediaType": "0", "BusType": "7", "HealthStatus": "0",
         "OperationalStatus": "2", "Size": 32015679488, "Reliability": None},
    ],
}


def fake(text, code=0):
    calls = []

    def runner(args):
        calls.append(args)
        return code, text, ""
    runner.calls = calls
    return runner


def test_ssd_and_failing_hard_disk_by_hand():
    res = core.run({"temp": "60", "wear": "80"}, fake(json.dumps(ADMIN)))
    items = dict(res.items)
    assert items["Overall"] == core.BAD
    assert items["Drives checked"] == "2"                      # the USB stick is hidden by default
    assert items["Details"] == "complete"
    ssd, hdd = res.rows
    assert ssd[:4] == ["Disk 0", "Samsung SSD 980 500GB", "SSD · NVMe", "500 GB"]
    assert ssd[6:] == ["41 °C", "3%", "8,766 h (~1.0 years)", "Healthy"]       # 8766 h = 365.25 days
    assert hdd[2] == "HDD · SATA" and hdd[3] == "1.00 TB"
    assert hdd[4] == "Pred Fail" and hdd[5] == "Warning"
    assert hdd[8] == "43,830 h (~5.0 years)"
    assert hdd[9] == ("Back up now: the drive may fail: the drive's own SMART check says \"Pred Fail\"; its status "
                      "is Predictive Failure; 12 read/write errors could not be corrected; Windows shows a health warning")
    assert "Copy your important files" in res.note and "1 USB/SD drive not shown" in res.note


def test_warnings_for_heat_and_wear_and_named_codes():
    hot = json.loads(json.dumps(ADMIN))
    hot["drives"] = hot["drives"][:1]
    hot["disks"] = hot["disks"][:1]
    hot["disks"][0].update(MediaType="SSD", BusType="NVMe", HealthStatus="Healthy")   # names instead of numbers
    hot["disks"][0]["Reliability"].update(Temperature=71, Wear=85)
    res = core.run({"temp": "70", "wear": "80"}, fake(json.dumps(hot)))
    assert dict(res.items)["Overall"] == core.WATCH
    assert res.rows[0][2] == "SSD · NVMe"
    assert res.rows[0][9] == "Keep an eye on it: 85% of its rated life is used; it is hot (71 °C)"
    cool = core.run({"temp": "72", "wear": "90"}, fake(json.dumps(hot)))
    assert cool.rows[0][9] == "Healthy"                       # 71 °C < 72 and 85% < 90
    assert core.code_name("99", core.BUS) == "code 99"


def test_without_admin_and_usb_included():
    user = json.loads(json.dumps(ADMIN))
    user["admin"] = False
    for d in user["disks"]:
        d["Reliability"] = None
    res = core.run({"removable": True}, fake(json.dumps(user)))
    assert dict(res.items)["Details"].startswith("partial: run as administrator")
    assert [r[0] for r in res.rows] == ["Disk 0", "Disk 1", "Disk 2"]
    assert res.rows[0][6:9] == ["—", "—", "—"]
    assert res.rows[2][2] == "Unspecified · USB" and res.rows[2][9] == "Healthy"
    # an old PC where Get-PhysicalDisk lists nothing: the SMART status alone still counts
    old = {"admin": False, "drives": ADMIN["drives"][:2], "disks": None}
    r2 = core.run({}, fake(json.dumps(old)))
    assert [r[9].split(":")[0] for r in r2.rows] == ["Healthy", "Back up now"]


def test_bad_numbers_and_bad_output_are_refused_kindly():
    r = fake(json.dumps(ADMIN))
    with pytest.raises(InputError, match="valid number"):
        core.run({"temp": "hot"}, r)
    with pytest.raises(InputError, match="at least 30"):
        core.run({"temp": "-5"}, r)
    with pytest.raises(InputError, match="at most 100"):
        core.run({"wear": "250"}, r)
    assert r.calls == []
    with pytest.raises(InputError, match="could not read"):
        core.run({}, fake("Access is denied."))
    with pytest.raises(InputError, match="did not list any drives"):
        core.run({}, fake('{"admin": false, "drives": [], "disks": []}'))
    usb_only = {"admin": True, "drives": [], "disks": [ADMIN["disks"][2]]}
    with pytest.raises(InputError, match="Include USB"):
        core.run({}, fake(json.dumps(usb_only)))
