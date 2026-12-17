import json
from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

TODAY = date(2026, 12, 17)
SAMPLE = {
    "drivers": [
        {"DeviceName": "Realtek PCIe GbE Family Controller", "DeviceClass": "NET", "DriverProviderName": "Realtek",
         "DriverVersion": "10.68.815.2023", "DriverDate": "2023-08-15", "IsSigned": True, "InfName": "oem12.inf",
         "DeviceID": "PCI\\VEN_10EC&DEV_8168\\01"},
        {"DeviceName": "Intel(R) HD Graphics 520", "DeviceClass": "DISPLAY", "DriverProviderName": "Intel Corporation",
         "DriverVersion": "20.19.15.4531", "DriverDate": "20161028000000.******+000", "IsSigned": True,
         "InfName": "oem3.inf", "DeviceID": "PCI\\VEN_8086&DEV_1916\\02"},
        {"DeviceName": "HID Keyboard Device", "DeviceClass": "Keyboard", "DriverProviderName": "Microsoft",
         "DriverVersion": "10.0.22621.1", "DriverDate": "2006-06-21", "IsSigned": True, "InfName": "keyboard.inf",
         "DeviceID": "HID\\VID_046D\\03"},
        {"DeviceName": "Bluetooth Device", "DeviceClass": "Bluetooth", "DriverProviderName": "Realtek Semiconductor Corp.",
         "DriverVersion": "1.5.1012.3", "DriverDate": "2019-03-01", "IsSigned": False, "InfName": "oem40.inf",
         "DeviceID": "usb\\vid_0bda&pid_b00a\\04"},
        {"DeviceName": "USB Mass Storage Device", "DeviceClass": "USB", "DriverProviderName": "Microsoft",
         "DriverVersion": "10.0.22621.2506", "DriverDate": "2006-06-21", "IsSigned": True, "InfName": "usbstor.inf",
         "DeviceID": "USB\\VID_0781&PID_5567\\05"},
    ],
    "problems": [
        {"Name": "Bluetooth Device", "PNPClass": "Bluetooth", "DeviceID": "USB\\VID_0BDA&PID_B00A\\04",
         "ConfigManagerErrorCode": 43},
        {"Name": "PCI Simple Communications Controller", "PNPClass": None, "DeviceID": "PCI\\VEN_8086&DEV_9D3A\\06",
         "ConfigManagerErrorCode": 28},
        {"Name": "USB Mass Storage Device", "PNPClass": "USB", "DeviceID": "USB\\VID_0781&PID_5567\\05",
         "ConfigManagerErrorCode": 45},
    ],
}


def fake(text, code=0):
    calls = []

    def runner(args):
        calls.append(args)
        return code, text, ""
    runner.calls = calls
    return runner


def run(v):
    return core.run(v, fake(json.dumps(SAMPLE)), TODAY)


def test_full_report_ages_and_problem_codes_by_hand():
    res = run({})
    assert [r[0] for r in res.rows] == ["PCI Simple Communications Controller", "Bluetooth Device",
                                        "Intel(R) HD Graphics 520", "HID Keyboard Device",
                                        "Realtek PCIe GbE Family Controller", "USB Mass Storage Device"]
    pci, bt, intel, hid, lan, usb = res.rows
    assert pci == ["PCI Simple Communications Controller", "—", "—", "—", "—", "—", "?",
                   "Code 28: drivers are not installed"]
    # 1 Mar 2019 -> 17 Dec 2026 = 2848 days = 7.8 years; the problem is matched although the ID case differs
    assert bt[4:] == ["2019-03-01", "7.8 years", "NO", "Code 43: stopped because it reported problems"]
    assert intel[4:] == ["2016-10-28", "10.1 years", "yes", "old"]                  # 3702 days
    assert lan[5] == "3.3 years" and lan[7] == "OK"                               # 1220 days
    assert hid[7] == "OK"                                       # Microsoft's 2006 placeholder date is not "old"
    assert usb[7] == "Code 45: not connected to the computer right now"
    items = dict(res.items)
    assert items["Drivers listed"] == "6 of 6"
    assert items["Devices with problems"] == "2 (first: Bluetooth Device, Code 43: stopped because it reported problems)"
    assert items["Non-Microsoft drivers 5+ years old"] == "2"
    assert items["Unsigned drivers"] == "1"


def test_filters_problems_old_unsigned_search_and_hiding_microsoft():
    assert [r[0] for r in run({"show": core.PROBLEMS}).rows] == ["PCI Simple Communications Controller",
                                                                 "Bluetooth Device", "USB Mass Storage Device"]
    assert [r[0] for r in run({"show": core.OLD, "years": "8"}).rows] == ["Intel(R) HD Graphics 520"]
    assert dict(run({"years": "8"}).items)["Non-Microsoft drivers 8+ years old"] == "1"
    assert [r[0] for r in run({"show": core.UNSIGNED}).rows] == ["Bluetooth Device"]
    assert [r[0] for r in run({"search": " REALTEK "}).rows] == ["Bluetooth Device", "Realtek PCIe GbE Family Controller"]
    hidden = [r[0] for r in run({"hide_ms": True}).rows]
    assert "HID Keyboard Device" not in hidden and "USB Mass Storage Device" in hidden   # kept: it has a code


def test_dates_and_empty_results():
    assert core.parse_date("/Date(1684281600000)/") == date(2023, 5, 17)
    assert core.parse_date("2023-02-30") is None and core.parse_date(None) is None
    one = {"drivers": {"DeviceName": "Future Device", "DriverDate": "2030-01-01", "DriverProviderName": "Acme"},
           "problems": None}
    res = core.run({}, fake(json.dumps(one)), TODAY)
    assert res.rows[0][5] == "—" and res.rows[0][7] == "OK"           # a date in the future has no age
    none = run({"search": "printer"})
    assert none.rows == [] and none.note.startswith("Nothing matches")


def test_bad_input_and_bad_output_are_refused_kindly():
    r = fake(json.dumps(SAMPLE))
    with pytest.raises(InputError, match="valid number"):
        core.run({"years": "old"}, r, TODAY)
    with pytest.raises(InputError, match="at least 1"):
        core.run({"years": "0"}, r, TODAY)
    with pytest.raises(InputError, match="Choose which drivers"):
        core.run({"show": "Printers"}, r, TODAY)
    with pytest.raises(InputError, match="too long"):
        core.run({"search": "x" * 101}, r, TODAY)
    assert r.calls == []
    with pytest.raises(InputError, match="could not read"):
        core.run({}, fake("Get-CimInstance : Invalid class"), TODAY)
    with pytest.raises(InputError, match="no device drivers"):
        core.run({}, fake('{"drivers": [], "problems": []}'), TODAY)
