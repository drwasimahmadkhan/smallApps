import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

PKT = timezone(timedelta(hours=5))
T10 = 134419752000000000          # 2026-12-17 10:00 UTC as a FILETIME (worked out in webcam-usage-monitor)


def e(name, cls, status, present, iid):
    return {"FriendlyName": name, "Class": cls, "Status": status, "Present": present, "InstanceId": iid}


PNP = json.dumps([
    e("Intel(R) Wireless Bluetooth(R)", "Bluetooth", "OK", True, r"USB\VID_8087&PID_0026\5&1A2B3C4D&0&10"),
    e("Microsoft Bluetooth Enumerator", "Bluetooth", "OK", True, r"BTH\MS_BTHBRB\7&1C0E4D2&0&1"),
    # a classic headset: the device and two of its services
    e("Airdopes 141", "Bluetooth", "OK", True, r"BTHENUM\DEV_001A7DDA7113\8&2A1C3E4F&0&BLUETOOTHDEVICE_001A7DDA7113"),
    e("Airdopes 141 Avrcp Transport", "Bluetooth", "OK", True,
      r"BTHENUM\{0000110e-0000-1000-8000-00805f9b34fb}_LOCALMFG&0002\7&2D1A8F6C&0&001A7DDA7113_C00000000"),
    e("Headphones (Airdopes 141 Stereo)", "AudioEndpoint", "OK", True,
      r"BTHENUM\{0000110b-0000-1000-8000-00805f9b34fb}_LOCALMFG&0002\7&2D1A8F6C&0&001A7DDA7113_C00000000"),
    # a Bluetooth LE mouse that is switched off
    e("MX Anywhere 3", "Bluetooth", "Unknown", False, r"BTHLE\DEV_E1234567890A\7&3B2A1C0D&0&E1234567890A"),
    e("Bluetooth Low Energy GATT compliant HID device", "HIDClass", "Unknown", False,
      r"BTHLEDEVICE\{00001812-0000-1000-8000-00805f9b34fb}_DEV_VID&02046D_PID&B023_REV&0007_E1234567890A\9&1&0"),
    # a phone named in Urdu, whose serial-port service has a driver problem
    e("علی کا فون", "Bluetooth", "OK", True, r"BTHENUM\DEV_A0B1C2D3E4F5\8&1&0&BLUETOOTHDEVICE_A0B1C2D3E4F5"),
    e("Standard Serial over Bluetooth link (COM5)", "Ports", "Error", True,
      r"BTHENUM\{00001101-0000-1000-8000-00805f9b34fb}_LOCALMFG&0000\7&1&0&A0B1C2D3E4F5_C00000000"),
    e("Hands-Free Audio", "MEDIA", "OK", True, r"BTHHFENUM\BthHFPAudio\8&2F1D&0&97"),     # no address in it
])
REG = {"001a7dda7113": {"Name": "Airdopes 141".encode() + b"\x00", "LastConnected": T10},
       "a0b1c2d3e4f5": {"Name": b"\xd8\xb9\xd9\x84\xdb\x8c\x00", "LastSeen": (T10 - 3600 * 10_000_000).to_bytes(8, "little")},
       "112233445566": {"Name": b"Old speaker\x00"},          # no Windows entries left: unpaired, not listed
       "not-an-address": {}}


def test_addresses_come_from_every_kind_of_entry():
    assert core.address_of(r"BTHENUM\DEV_001A7DDA7113\8&2A1C3E4F&0&BLUETOOTHDEVICE_001A7DDA7113") == "00:1A:7D:DA:71:13"
    # the GUID's last group (00805f9b34fb) is 12 hex digits too and must not be taken
    assert core.address_of(r"BTHENUM\{0000110b-0000-1000-8000-00805f9b34fb}_LOCALMFG&0002\7&2D1A8F6C&0&001A7DDA7113"
                           r"_C00000000") == "00:1A:7D:DA:71:13"
    assert core.address_of(r"BTHLEDEVICE\{00001812-0000-1000-8000-00805f9b34fb}_DEV_VID&02046D_PID&B023_REV&0007_"
                           r"E1234567890A\9&1&0") == "E1:23:45:67:89:0A"
    assert core.address_of(r"USB\VID_8087&PID_0026\5&1A2B3C4D&0&10") is None
    assert core.address_of(r"BTHHFENUM\BthHFPAudio\8&2F1D&0&97") is None


def test_one_row_per_device_with_kind_state_and_time():
    res = core.run({"show": core.ALL}, PNP, REG, lambda d: d.astimezone(PKT))
    items = dict(res.items)
    assert items["Paired devices"] == "3" and items["Ready now"] == "1"
    assert items["With a problem"] == "علی کا فون"
    assert items["This PC's Bluetooth adapter"] == "Intel(R) Wireless Bluetooth(R) (working)"
    rows = {r[0]: r for r in res.rows}
    head = rows["Airdopes 141"]
    assert head[1:5] == ["00:1A:7D:DA:71:13", "Audio (headphones, speaker)", "Classic", "Ready"]
    assert head[5] == "2026-12-17 15:00" and head[6] == 3          # 10:00 UTC = 15:00 Pakistan time
    mouse = rows["MX Anywhere 3"]
    assert mouse[2:5] == ["Input device (keyboard, mouse, pen or controller)", "Bluetooth LE", "Not connected"]
    phone = rows["علی کا فون"]
    assert phone[2] == "Serial port (COM)" and phone[4] == "Problem (driver error)"
    assert phone[5] == "2026-12-17 14:00"                            # only LastSeen (9:00 UTC) was recorded


def test_filters_search_and_detail_view():
    assert [r[0] for r in core.run({"show": core.NOT_NOW}, PNP, REG).rows] == ["MX Anywhere 3"]
    assert [r[0] for r in core.run({"show": core.NOW}, PNP, REG).rows] == ["Airdopes 141"]
    assert [r[0] for r in core.run({"search": "e1:23"}, PNP, REG).rows] == ["MX Anywhere 3"]
    assert [r[0] for r in core.run({"search": "a0b1c2"}, PNP, REG).rows] == ["علی کا فون"]
    detail = core.run({"details": True, "search": "airdopes"}, PNP, {})
    assert len(detail.rows) == 3 and detail.columns[2] == "Windows entry"
    assert detail.rows[2][2] == "Headphones (Airdopes 141 Stereo)"


def test_name_falls_back_to_registry_then_services():
    only_services = json.dumps([e("Bluetooth Device (RFCOMM Protocol TDI)", "Bluetooth", "OK", True,
                                  r"BTHENUM\{00001105-0000-1000-8000-00805f9b34fb}_LOCALMFG&0\7&1&0&112233445566_C00000000"),
                                e("Galaxy Buds2", "AudioEndpoint", "OK", True,
                                  r"BTHENUM\{0000110b-0000-1000-8000-00805f9b34fb}_LOCALMFG&0\7&1&0&112233445566_C00000000")])
    assert core.run({}, only_services, {}).rows[0][0] == "Galaxy Buds2"
    assert core.run({}, only_services, {"112233445566": {"Name": b"Buds of Sana\x00junk"}}).rows[0][0] == "Buds of Sana"
    assert core.filetime(b"\x00" * 8) is None and core.filetime(-1) is None


def test_bad_input_and_empty_lists_are_refused_kindly():
    with pytest.raises(InputError, match="no Bluetooth adapter"):
        core.run({}, "[]", {})
    with pytest.raises(InputError, match="unreadable"):
        core.run({}, "<xml/>", {})
    with pytest.raises(InputError, match="Choose which"):
        core.run({"show": "Paired yesterday"}, PNP, REG)
    with pytest.raises(InputError, match="at most 200"):
        core.run({"search": "x" * 300}, PNP, REG)
    radios = json.dumps([e("Old CSR dongle", "Bluetooth", "Unknown", False, r"USB\VID_0A12&PID_0001\2"),
                         e("Realtek Bluetooth Adapter", "Bluetooth", "Error", True, r"USB\VID_0BDA&PID_B00A\1")])
    res = core.run({}, radios, {})
    assert res.rows == [] and dict(res.items)["This PC's Bluetooth adapter"] == \
        "Realtek Bluetooth Adapter (error); Old CSR dongle (not plugged in)"
